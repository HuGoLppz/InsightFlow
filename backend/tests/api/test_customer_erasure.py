"""Borrar los datos de un cliente (D146)."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.api.deps import get_storage
from app.models import (ActivityLog, BatchStatus, CodeKind, CompanyMembership, ImportedLine, MergedCode, Role)
from app.services.imports.persistence import as_storage, batch_prefix

pytestmark = pytest.mark.db


@pytest.fixture
def world(db, client, dev_user, make_company, join, make_batch, make_line):
    company, other = make_company(), make_company("Otra")
    join(dev_user, company, Role.OWNER)
    batches = []
    for index, (owner, refs) in enumerate([(company, ("ANA", "ANA-2", "LUIS")), (company, ("LUIS",)),
                                           (other, ("ANA",))]):
        batch = make_batch(owner, content=str(index).encode())
        batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
        batch.summary = {}
        for row, ref in enumerate(refs, start=2):
            make_line(batch, row, customer_ref=ref, customer_email=f"{ref}@example.com", customer_name=f"Sra. {ref}",
                      amount=Decimal(10))
        batches.append(batch)
    db.add(MergedCode(company_id=company.id, kind=CodeKind.CUSTOMER, code="ANA-2", main_code="ANA", joined_to="ANA",
                      created_by=dev_user.id))
    db.commit()

    class World:
        url = f"/companies/{company.id}/customer-erasure"
    World.client, World.db, World.company, World.batches, World.user = client, db, company, batches, dev_user
    return World


def _people(w, batch):
    w.db.expire_all()
    return sorted(((line.customer_ref, line.customer_email, line.customer_name) for line in w.db.scalars(
        select(ImportedLine).where(ImportedLine.import_batch_id == batch.id))), key=str)


def test_it_erases_the_person_and_keeps_the_sales(world):
    response = world.client.post(world.url, json={"customer": "ANA-2"})      # También por su otro código.

    assert response.status_code == 200, response.text
    assert response.json() == {"lines": 2, "batches": 1, "files_pending": 0}
    first, second, others = world.batches
    luis = ("LUIS", "LUIS@example.com", "Sra. LUIS")
    assert _people(world, first) == sorted([luis, (None, None, None), (None, None, None)], key=str)
    assert _people(world, second) == [luis]
    assert _people(world, others) == [("ANA", "ANA@example.com", "Sra. ANA")]       # La otra empresa, igual.
    assert world.db.scalar(select(MergedCode)) is None
    # El registro dice que se hizo, pero no a quién.
    entry = world.db.scalar(select(ActivityLog).where(ActivityLog.action == "customer.erased"))
    assert "ANA" not in f"{entry.target}{entry.detail}"


def test_the_original_file_goes_too(world, tmp_path):
    store = as_storage(world.client.app.dependency_overrides[get_storage]())
    source = tmp_path / "ventas.csv"
    source.write_bytes(b"ANA;10")
    prefix = batch_prefix(world.batches[0])
    store.save(f"{prefix}/original.csv", source)

    world.client.post(world.url, json={"customer": "ANA"})

    assert list(store.keys(prefix)) == []


def test_who_cannot_and_who_is_not_there(world):
    assert world.client.post(world.url, json={"customer": "NADIE"}).status_code == 404
    member = world.db.scalar(select(CompanyMembership).where(CompanyMembership.company_id == world.company.id))
    member.role = Role.ANALYST
    world.db.commit()
    assert world.client.post(world.url, json={"customer": "ANA"}).status_code == 403


def test_it_waits_for_the_files_being_read(world, make_batch):
    make_batch(world.company, content=b"en cola")
    world.db.commit()
    assert world.client.post(world.url, json={"customer": "ANA"}).status_code == 409
