"""Totales precalculados de las líneas (etapa E, tarea E2).

Los indicadores no recorren las líneas: leen dos tablas que la base de datos
mantiene sola al insertar o borrar líneas:

- sales_buckets: totales de cada carga y moneda por tramo de 15 minutos (UTC).
  Cualquier zona horaria actual tiene un desfase múltiplo de 15 minutos, así que
  un día local es siempre una suma exacta de tramos, sea cual sea la zona de la
  empresa, y cambiar la zona no obliga a recalcular nada.
- sales_documents: documentos distintos con alguna venta, por tramo, para contar
  pedidos sin sumar dos veces un documento.

Estos tests comparan los totales con lo que dicen las líneas.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import DBAPIError

from app.models import Company, SalesBucket, SalesDocument, ImportedLine
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, UNIT_TYPES, summary

pytestmark = pytest.mark.db

T0 = datetime(2026, 3, 10, 9, 0, tzinfo=timezone.utc)     # Inicio de un tramo.


@pytest.fixture
def batch(make_company, make_batch):
    return make_batch(make_company())


@pytest.fixture
def add(make_line):
    rows = iter(range(2, 10_000))

    def make(batch, when=T0, amount="10", *, line_type=LineType.SALE, doc="F-1", qty="1",
             currency="EUR", cost=None):
        return make_line(batch, row=next(rows), transaction_date=when, amount=Decimal(amount),
                         line_type=line_type, document_id=doc, currency=currency,
                         cost_amount=None if cost is None else Decimal(cost),
                         quantity=None if qty is None else Decimal(qty))
    return make


def buckets(db, batch) -> list[SalesBucket]:
    db.expire_all()
    return list(db.scalars(select(SalesBucket).where(SalesBucket.import_batch_id == batch.id)
                           .order_by(SalesBucket.currency, SalesBucket.bucket_start)))


def documents(db, batch) -> set[tuple]:
    return {(d.currency, d.bucket_start, d.document_id) for d in db.scalars(
        select(SalesDocument).where(SalesDocument.import_batch_id == batch.id))}


def test_lines_of_the_same_quarter_hour_and_currency_add_up(db, batch, add):
    add(batch, T0, "10.50", qty="2")
    add(batch, T0 + timedelta(minutes=14, seconds=59), "4.50", qty="1", doc="F-2")
    add(batch, T0 + timedelta(minutes=15), "1", qty="1")        # Tramo siguiente.

    first, second = buckets(db, batch)
    assert (first.bucket_start, first.line_count, first.net_amount, first.units) == \
        (T0, 2, Decimal("15.00"), Decimal("3"))
    assert first.first_transaction_at == T0
    assert (second.bucket_start, second.line_count) == (T0 + timedelta(minutes=15), 1)


def test_each_line_type_counts_where_the_indicators_say(db, batch, add):
    # Une los totales de la base de datos con las listas de indicators.py (D1, D24).
    for minute, line_type in enumerate(LineType):
        add(batch, T0 + timedelta(minutes=15 * minute), "1", line_type=line_type, qty="1")

    by_start = {b.bucket_start: b for b in buckets(db, batch)}
    for minute, line_type in enumerate(LineType):
        bucket = by_start[T0 + timedelta(minutes=15 * minute)]
        assert bucket.net_amount == (1 if line_type in NET_SALES_TYPES else 0), line_type
        assert bucket.net_line_count == (1 if line_type in NET_SALES_TYPES else 0), line_type
        assert bucket.units == (1 if line_type in UNIT_TYPES else 0), line_type


def test_missing_documents_and_quantities_are_counted(db, batch, add):
    add(batch, doc=None)                                        # Venta sin documento.
    add(batch, line_type=LineType.SHIPPING, doc=None)           # No es venta: no cuenta.
    add(batch, line_type=LineType.RETURN, qty=None)             # Devolución sin cantidad.
    add(batch, line_type=LineType.FEE, qty=None)                # No lleva unidades.

    [bucket] = buckets(db, batch)
    assert bucket.sales_without_document == 1
    assert bucket.unit_lines_without_quantity == 1


def test_the_cost_and_the_net_sales_of_the_lines_that_have_it(db, batch, add):
    # D79: el margen se calcula solo con las líneas con coste, y sin recorrerlas.
    add(batch, amount="100", cost="40")
    add(batch, amount="-10", cost="-4", line_type=LineType.RETURN)
    add(batch, amount="15")                                     # Sin coste.
    add(batch, amount="0", cost="2.50")                         # Un regalo.
    add(batch, amount="9", cost="6", line_type=LineType.SHIPPING)      # No es venta neta.

    [bucket] = buckets(db, batch)
    assert bucket.net_amount == Decimal("105")
    assert (bucket.costed_net_amount, bucket.cost_amount, bucket.costed_line_count) == \
        (Decimal("90"), Decimal("38.50"), 3)


def test_the_net_sales_with_cost_follow_the_types_of_the_net_sales(db, batch, add):
    for minute, line_type in enumerate(LineType):
        add(batch, T0 + timedelta(minutes=15 * minute), "2", line_type=line_type, cost="1")

    for bucket, line_type in zip(buckets(db, batch), LineType, strict=True):
        counted = 1 if line_type in NET_SALES_TYPES else 0
        assert (bucket.costed_net_amount, bucket.cost_amount, bucket.costed_line_count) == \
            (2 * counted, counted, counted), line_type


def test_lines_without_cost_leave_its_totals_at_zero(db, batch, add):
    add(batch, amount="100")

    [bucket] = buckets(db, batch)
    assert (bucket.costed_net_amount, bucket.cost_amount, bucket.costed_line_count) == (0, 0, 0)


def test_currencies_are_kept_apart(db, batch, add):
    add(batch, amount="10", currency="EUR")
    add(batch, amount="7", currency="GBP")

    assert [(b.currency, b.net_amount) for b in buckets(db, batch)] == \
        [("EUR", Decimal("10")), ("GBP", Decimal("7"))]


def test_documents_with_a_sale_are_listed_once_per_quarter_hour(db, batch, add):
    add(batch, doc="F-1")
    add(batch, doc="F-1")                                       # Misma factura, otra línea.
    add(batch, doc="F-2", line_type=LineType.RETURN)            # Sin venta: no es pedido.
    add(batch, T0 + timedelta(hours=1), doc="F-1")

    assert documents(db, batch) == {("EUR", T0, "F-1"), ("EUR", T0 + timedelta(hours=1), "F-1")}


def test_lines_inserted_in_bulk_are_added_to_existing_totals(db, batch, add):
    add(batch, amount="1")
    db.execute(text(
        "INSERT INTO sales_lines (company_id, import_batch_id, source_row_number, "
        "transaction_date, line_type, amount, currency, document_id, quantity) "
        "SELECT :company, :batch, n, :when, 'sale', 2, 'EUR', 'F-' || n, 1 "
        "FROM generate_series(100, 104) AS n"),
        {"company": batch.company_id, "batch": batch.id, "when": T0})

    [bucket] = buckets(db, batch)
    assert (bucket.line_count, bucket.net_amount) == (6, Decimal("11"))
    assert len(documents(db, batch)) == 6


def test_deleting_the_lines_of_a_batch_removes_only_its_totals(db, batch, add, make_batch):
    other = make_batch(db.get(Company, batch.company_id), content=b"otro")
    add(batch)
    add(other)

    db.execute(delete(ImportedLine).where(ImportedLine.import_batch_id == batch.id))

    assert buckets(db, batch) == [] and documents(db, batch) == set()
    assert len(buckets(db, other)) == 1 and len(documents(db, other)) == 1


def test_lines_cannot_be_changed_once_written(db, batch, add):
    # Los totales se calculan al insertar: cambiar una línea los dejaría desfasados.
    line = add(batch)
    with pytest.raises(DBAPIError, match="no se modifican"):
        with db.begin_nested():
            db.execute(update(ImportedLine).where(ImportedLine.id == line.id).values(amount=99))


# --- Zonas horarias -------------------------------------------------------------

def test_a_zone_with_half_hour_offset_gets_exact_days(db, batch, add, access_to):
    company = db.get(Company, batch.company_id)
    company.timezone = "Asia/Kolkata"                           # UTC+5:30
    kolkata = ZoneInfo("Asia/Kolkata")
    add(batch, datetime(2026, 3, 10, 23, 59, tzinfo=kolkata), "5")      # Día 10.
    add(batch, datetime(2026, 3, 11, 0, 0, tzinfo=kolkata), "7")        # Día 11.
    batch.status, batch.confirmed_at = "confirmed", datetime.now(timezone.utc)
    db.flush()

    day = summary(db, access=access_to(company), date_from=date(2026, 3, 11),
                  date_to=date(2026, 3, 11))
    assert day.current.by_currency[0].net_sales.value == Decimal("7")


def test_a_period_not_aligned_to_quarter_hours_is_rejected(db, batch, access_to):
    # Antes de 1901, Madrid usaba la hora solar media (UTC-0:14:44).
    with pytest.raises(ValueError, match="15 minutos"):
        summary(db, access=access_to(db.get(Company, batch.company_id)), date_from=date(1890, 1, 1),
                date_to=date(1890, 1, 31))
