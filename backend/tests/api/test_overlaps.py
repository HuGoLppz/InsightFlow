"""GET …/imports/{id}/overlaps (D69). Las reglas: tests/db/test_overlaps.py."""

from datetime import datetime, timezone

import pytest

from app.models import BatchStatus, Role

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
        "first_day": "2010-12-01", "last_day": "2010-12-01"}]}
    foreign = make_batch(other)
    assert client.get(f"/companies/{company.id}/imports/{foreign.id}/overlaps").status_code == 404
