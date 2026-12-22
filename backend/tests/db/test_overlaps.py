"""Aviso de líneas que ya están en otra carga confirmada (D69, IMPORT_FORMAT.md §2.6)."""

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role
from app.services.imports import overlaps
from app.services.imports.persistence import BatchNotFound

pytestmark = pytest.mark.db


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def load(db, make_batch, make_line, company):
    """Una carga con sus líneas; cada línea, lo que cambia respecto a una venta cualquiera."""
    def make(name, *lines, status=BatchStatus.CONFIRMED, of=None):
        batch = make_batch(of or company, content=name.encode())
        batch.source_filename, batch.status = name, status
        if status == BatchStatus.CONFIRMED:
            batch.confirmed_at = datetime.now(timezone.utc)
        db.flush()
        for row, changes in enumerate(lines, start=2):
            make_line(batch, row=row, **(dict(
                transaction_date=datetime(2026, 1, 31, 10, tzinfo=timezone.utc), document_id="F-1",
                product_ref="A", customer_ref="C1", quantity=Decimal(2), amount=Decimal("10.00"),
                currency="EUR") | changes))
        return batch
    return make


def pending(load, *lines):
    return load("nuevo.csv", *lines, status=BatchStatus.PENDING_REVIEW)


def at(day, hour=10, month=1):
    return {"transaction_date": datetime(2026, month, day, hour, tzinfo=timezone.utc)}


def test_counts_the_lines_that_are_in_each_confirmed_load(db, owner, load):
    january = load("enero.csv", at(1), at(30), at(31))
    other = load("otro.csv", at(31))
    new = pending(load, at(30), at(31), at(1, month=2))

    found = overlaps.find(db, access=owner, batch_id=new.id)

    assert found.lines == 2                     # La del 31 está en las dos, pero es una línea.
    assert [(b.batch_id, b.source_filename, b.lines, b.first_day, b.last_day) for b in found.batches] == [
        (january.id, "enero.csv", 2, date(2026, 1, 30), date(2026, 1, 31)),
        (other.id, "otro.csv", 1, date(2026, 1, 31), date(2026, 1, 31))]


@pytest.mark.parametrize("change", [
    at(31, hour=11), {"document_id": "F-2"}, {"product_ref": "B"}, {"customer_ref": "C2"},
    {"quantity": Decimal(3)}, {"amount": Decimal("10.01")}, {"currency": "USD"},
    {"document_id": None}, {"quantity": None},
])
def test_a_line_that_differs_in_anything_is_another_line(db, owner, load, change):
    load("enero.csv", {})
    assert overlaps.find(db, access=owner, batch_id=pending(load, change).id).lines == 0


def test_missing_data_matches_missing_data(db, owner, load):
    empty = dict(document_id=None, product_ref=None, customer_ref=None, quantity=None)
    load("enero.csv", empty)
    assert overlaps.find(db, access=owner, batch_id=pending(load, empty).id).lines == 1


@pytest.mark.parametrize("old, new, lines", [("L1", "L1", 1), ("L1", None, 1), ("L1", "L2", 0)])
def test_different_line_ids_are_different_lines(db, owner, load, old, new, lines):
    load("enero.csv", {"external_line_id": old})
    batch = pending(load, {"external_line_id": new})
    assert overlaps.find(db, access=owner, batch_id=batch.id).lines == lines


def test_repeated_lines_in_both_files_are_counted_once_each(db, owner, load):
    load("enero.csv", {}, {}, {})
    assert overlaps.find(db, access=owner, batch_id=pending(load, {}, {}).id).lines == 2


def test_only_confirmed_loads_count(db, owner, load):
    load("sin-confirmar.csv", {}, status=BatchStatus.PENDING_REVIEW)
    reverted = load("revertida.csv", {})
    reverted.status, reverted.reverted_at = BatchStatus.REVERTED, datetime.now(timezone.utc)
    db.flush()
    assert overlaps.find(db, access=owner, batch_id=pending(load, {}).id) == overlaps.Overlaps(0, [])


def test_the_days_are_those_of_the_company(db, owner, company, load):
    company.timezone = "Asia/Tokyo"
    load("enero.csv", at(31, hour=20))
    (batch,) = overlaps.find(db, access=owner, batch_id=pending(load, at(31, hour=20)).id).batches
    assert batch.first_day == date(2026, 2, 1)


def test_another_company_is_never_compared_nor_read(db, owner, load, make_company, access_to):
    other = make_company("Otra")
    foreign = load("ajeno.csv", {}, of=other)
    assert overlaps.find(db, access=owner, batch_id=pending(load, {}).id).lines == 0
    with pytest.raises(BatchNotFound):
        overlaps.find(db, access=owner, batch_id=foreign.id)


def test_a_load_without_lines_has_no_overlaps(db, company, access_to, load):
    load("enero.csv", {})
    reader = access_to(company, Role.READER)
    assert overlaps.find(db, access=reader, batch_id=pending(load).id).lines == 0
