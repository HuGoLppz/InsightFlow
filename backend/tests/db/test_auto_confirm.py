"""Confirmar solo las líneas nuevas (D137) y confirmar solas las cargas limpias (D138)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text, update

from app.models import (ActivityLog, BatchStatus, CompanyMembership, ImportBatch, ImportProfile,
                        ImportedLine, Role, SalesBucket, SalesDocument, SearchEntry)
from app.services.imports import auto_confirm, overlaps
from app.services.imports.persistence import BatchNotReady
from app.services.imports.profiles import load_builtin_profile
from app.services.imports.queue import confirm_batch, enqueue_import
from app.worker import work_once

pytestmark = pytest.mark.db

HEADER = ("Exportación TPV\nId línea;Ticket;Fecha;Hora;Código;Artículo;Unidades;PVP;Descuento;IVA %;"
          "Estado;Cliente;País\n")


def sale(n, day=1, amount="12,10", ticket=True, line=None, product="A"):
    number = f"T{n}" if ticket else ""
    return f"{line or ''};{number};{day:02d}/06/2025;10:{n:02d};{product};Taza;1;{amount} €;0;21;Completado;C1;España\n"


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def profile(db, company):
    row = ImportProfile(company_id=company.id, name="TPV", auto_confirm=True,
                        definition=load_builtin_profile("tpv_tienda").model_dump(mode="json"))
    db.add(row)
    db.commit()
    return row


@pytest.fixture
def load(db, owner, profile, tmp_path):
    """Sube un archivo con esas filas y deja que el trabajador lo lea."""
    def run(*rows, name="ventas.csv", access=owner) -> ImportBatch:
        path = tmp_path / name
        path.write_text(HEADER + "".join(rows), encoding="cp1252")
        batch = enqueue_import(db, access=access, path=path, storage=tmp_path / "storage",
                               profile=load_builtin_profile("tpv_tienda"), profile_id=profile.id)
        assert work_once(db, storage=tmp_path / "storage") == batch.id
        db.expire_all()
        return db.get(ImportBatch, batch.id)
    return run


@pytest.fixture
def confirmed(db, owner, load):
    """La primera, que siempre confirma una persona."""
    def run(*rows, name="primera.csv") -> ImportBatch:
        return confirm_batch(db, access=owner, batch_id=load(*rows, name=name).id)
    return run


def rows_of(db, batch) -> list[int]:
    return list(db.scalars(select(ImportedLine.source_row_number)
                           .where(ImportedLine.import_batch_id == batch.id)
                           .order_by(ImportedLine.source_row_number)))


def totals(db, batch):
    return db.execute(select(func.sum(SalesBucket.line_count), func.sum(SalesBucket.net_amount))
                      .where(SalesBucket.import_batch_id == batch.id)).one()


# --- Solo las nuevas (D137) -------------------------------------------------------

def test_only_the_new_lines_are_confirmed_and_every_total_says_so(db, owner, profile, confirmed, load):
    profile.auto_confirm = False
    db.commit()
    confirmed(sale(1), sale(2))
    new = load(sale(2), sale(3), sale(4, amount="24,20"))
    assert overlaps.find(db, access=owner, batch_id=new.id).removable == 1

    batch = confirm_batch(db, access=owner, batch_id=new.id, only_new=True)

    assert batch.status is BatchStatus.CONFIRMED and not batch.auto_confirmed
    assert rows_of(db, batch) == [4, 5]
    lines, net = totals(db, batch)
    assert (lines, net) == (2, Decimal("30.0000"))
    assert set(db.scalars(select(SalesDocument.document_id)
                          .where(SalesDocument.import_batch_id == batch.id))) == {"T3", "T4"}
    assert db.scalar(select(func.sum(SearchEntry.lines)).where(
        SearchEntry.import_batch_id == batch.id, SearchEntry.kind == "product")) == 2
    summary = batch.summary
    assert (summary["rows_read"], summary["rows_imported"], summary["lines_already_imported"]) == (3, 2, 1)
    assert Decimal(summary["amount_by_currency"]["EUR"]["sale"]) == 30
    assert summary["line_type_counts"] == {"sale": 2}


def test_confirming_everything_still_counts_it_twice_if_asked(db, owner, profile, confirmed, load):
    profile.auto_confirm = False
    db.commit()
    confirmed(sale(1))
    batch = confirm_batch(db, access=owner, batch_id=load(sale(1), sale(2)).id)
    assert rows_of(db, batch) == [3, 4] and batch.summary["lines_already_imported"] == 0


def test_an_identical_sale_is_removed_as_many_times_as_it_was_already_there(db, owner, make_batch, make_line, company):
    old, new = make_batch(company, content=b"1"), make_batch(company, content=b"2")
    old.status, old.confirmed_at, new.status = (
        BatchStatus.CONFIRMED, datetime.now(timezone.utc), BatchStatus.PENDING_REVIEW)
    for row in (2, 3):
        make_line(old, row=row, document_id="F")
    for row in (2, 3, 4):
        make_line(new, row=row, document_id="F")
    found = overlaps.find(db, access=owner, batch_id=new.id)
    assert (found.lines, found.removable) == (3, 2)


@pytest.mark.parametrize("old, new, removed", [
    (["L1"], ["L1", "L2"], [2]), ([None], ["L1", "L2"], [2]), (["L1"], [None, None], [2]),
    (["L1", "L2"], ["L3"], []), (["L1", None], ["L1", None, None], [2, 3]), ([None], [None, "L9"], [3])])
def test_line_ids_are_respected(db, owner, make_batch, make_line, company, old, new, removed):
    first, second = make_batch(company, content=b"1"), make_batch(company, content=b"2")
    first.status, first.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, line in enumerate(old, start=2):
        make_line(first, row=row, external_line_id=line, quantity=None)
    ids = {make_line(second, row=row, external_line_id=line, quantity=None).id: row
           for row, line in enumerate(new, start=2)}
    found = overlaps.repeated_line_ids(db, access=owner, batch_id=second.id)
    assert sorted(ids[i] for i in found) == removed


def test_with_nothing_new_it_is_not_confirmed(db, owner, profile, confirmed, load):
    profile.auto_confirm = False
    db.commit()
    confirmed(sale(1), sale(2))
    batch = load(sale(2))
    with pytest.raises(BatchNotReady, match="nada nuevo"):
        confirm_batch(db, access=owner, batch_id=batch.id, only_new=True)
    db.expire_all()
    assert batch.status is BatchStatus.PENDING_REVIEW and rows_of(db, batch) == [3]


# --- Se confirman solas (D138) ----------------------------------------------------

def test_a_clean_load_confirms_itself_without_its_repeated_lines(db, confirmed, load):
    confirmed(sale(1), sale(2))
    batch = load(sale(2), sale(3))
    assert batch.status is BatchStatus.CONFIRMED
    assert batch.auto_confirmed and batch.review_reason is None
    assert rows_of(db, batch) == [4]
    assert db.scalar(select(func.count()).where(ActivityLog.action == "import.auto_confirmed")) == 1


def test_without_asking_for_it_nothing_confirms_itself(db, profile, confirmed, load):
    profile.auto_confirm = False
    db.commit()
    confirmed(sale(1))
    batch = load(sale(2))
    assert batch.status is BatchStatus.PENDING_REVIEW and batch.review_reason is None


@pytest.mark.parametrize("rows, reason", [
    ([sale(2), sale(3, amount="nada")], "errors"),
    ([sale(2, amount="1.210,00")], "unusual_amount"),
    ([sale(2, amount="0,12")], "unusual_amount"),
    ([sale(1)], "nothing_new"),
])
def test_anything_odd_waits_for_a_person_and_says_why(db, confirmed, load, rows, reason):
    confirmed(sale(1), sale(9))
    batch = load(*rows)
    assert (batch.status, batch.review_reason) == (BatchStatus.PENDING_REVIEW, reason)


def test_repeated_lines_without_an_order_wait_for_a_person(db, confirmed, load):
    confirmed(sale(1, ticket=False), sale(2, ticket=False))
    batch = load(sale(2, ticket=False), sale(3, ticket=False))
    assert batch.review_reason == "unclear_repeats"


def test_the_first_load_waits_and_so_does_the_first_after_changing_the_profile(db, confirmed, load):
    assert load(sale(1)).review_reason == "first_load"
    confirmed(sale(5))
    db.execute(text("UPDATE import_batches SET profile_snapshot = profile_snapshot || '{\"name\": \"otro\"}'"))
    db.commit()
    assert load(sale(6)).review_reason == "first_load"


def test_sales_from_the_future_wait(db, owner, confirmed, load):
    confirmed(sale(1))
    batch = load(sale(2), name="otra.csv")
    batch = db.get(ImportBatch, batch.id)
    access_time = datetime(2025, 5, 1, tzinfo=timezone.utc)
    assert auto_confirm._look(db, owner, batch, access_time)[0] == "future_dates"
    assert auto_confirm._look(db, owner, batch, access_time + timedelta(days=60))[0] is None


def test_someone_who_may_no_longer_import_cannot_confirm_through_the_worker(db, owner, company, profile, confirmed,
                                                                          tmp_path):
    confirmed(sale(1))
    path = tmp_path / "x.csv"
    path.write_text(HEADER + sale(2), encoding="cp1252")
    batch = enqueue_import(db, access=owner, path=path, storage=tmp_path / "storage",
                           profile=load_builtin_profile("tpv_tienda"), profile_id=profile.id)
    db.execute(update(CompanyMembership).where(CompanyMembership.user_id == owner.user_id)
               .values(role=Role.READER))
    db.commit()
    work_once(db, storage=tmp_path / "storage")
    db.expire_all()
    assert db.get(ImportBatch, batch.id).review_reason == "no_permission"
