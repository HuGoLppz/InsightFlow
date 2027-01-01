"""GET …/imports/{id}/overlaps (D69). Las reglas: tests/db/test_overlaps.py."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.models import BatchStatus, ImportedLine, Role

pytestmark = pytest.mark.db


def test_the_review_says_which_lines_are_already_loaded(client, dev_user, db, join, make_batch, make_company,
                                                       make_line):
    company, other = make_company("Tienda Centro"), make_company("Otra")
    join(dev_user, company, Role.READER)
    old, new = make_batch(company, content=b"1"), make_batch(company, content=b"2")
    old.status, old.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    new.status = BatchStatus.PENDING_REVIEW
    make_line(old)
    make_line(new)

    response = client.get(f"/companies/{company.id}/imports/{new.id}/overlaps")

    assert response.status_code == 200
    assert response.json() == {"lines": 1, "batches": [{
        "batch_id": str(old.id), "source_filename": "ventas.csv", "lines": 1,
        "first_day": "2010-12-01", "last_day": "2010-12-01"}],
        "removable": 1}
    foreign = make_batch(other)
    assert client.get(f"/companies/{company.id}/imports/{foreign.id}/overlaps").status_code == 404


def test_only_the_new_lines_can_be_confirmed(client, dev_user, db, join, make_batch, make_company, make_line):
    """Con la conexión de la API, que no es la propietaria de las tablas (D137)."""
    company = make_company()
    join(dev_user, company, Role.ADMIN)
    old, new = make_batch(company, content=b"1"), make_batch(company, content=b"2")
    old.status, old.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    new.status, new.summary = BatchStatus.PENDING_REVIEW, {"rows_imported": 2}
    make_line(old, document_id="P-1")
    make_line(new, document_id="P-1")
    make_line(new, row=3, document_id="P-2")
    db.commit()

    response = client.post(f"/companies/{company.id}/imports/{new.id}/confirm", params={"only_new": True})

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "confirmed"
    assert response.json()["summary"]["lines_already_imported"] == 1
    db.expire_all()
    assert db.scalars(select(ImportedLine.document_id).where(ImportedLine.import_batch_id == new.id)).all() == ["P-2"]
