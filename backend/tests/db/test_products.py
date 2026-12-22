"""Análisis de productos (InsightFlow.md §7.2, D34 y D35).

Cada cifra esperada está calculada a mano a partir de las líneas del propio test.
"""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus
from app.services.imports.canonical import LineType
from app.services.indicators import Granularity
from app.services.places import Place
from app.services.pagination import InvalidCursor
from app.services.products import ProductOrder, product_evolution, ranking, summary

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
_rows = itertools.count(2)
SALE, CANCEL, RETURN, DISCOUNT, SHIPPING = (LineType.SALE, LineType.CANCELLATION, LineType.RETURN,
                                            LineType.DISCOUNT, LineType.SHIPPING)


def at(y, m, d, h=12) -> datetime:
    return datetime(y, m, d, h, 0, tzinfo=MADRID)


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")     # Europe/Madrid.


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def batch(db, make_batch, company):
    def make(status=BatchStatus.CONFIRMED, target=None):
        b = make_batch(target or company)
        b.status = status
        if status is BatchStatus.CONFIRMED:
            b.confirmed_at = datetime.now(timezone.utc)
        db.flush()
        return b
    return make


@pytest.fixture
def line(make_line):
    def add(batch, ref, amount, *, name=None, qty="1", kind=SALE, when=None, code="GB",
            currency="EUR"):
        return make_line(batch, row=next(_rows), transaction_date=when or at(2026, 3, 10),
                         amount=Decimal(amount), line_type=kind, document_id="F-1",
                         product_ref=ref, product_name=name,
                         quantity=None if qty is None else Decimal(qty), currency=currency,
                         country_code=code)
    return add


PERIOD = {"date_from": date(2026, 3, 1), "date_to": date(2026, 3, 31)}


def products(db, owner, order=ProductOrder.NET_SALES, currency="EUR", **kwargs):
    return ranking(db, access=owner, currency=currency, order=order, **PERIOD | kwargs).items


def test_product_net_sales_are_sales_cancellations_and_returns_without_discounts(
        db, owner, batch, line):
    b = batch()
    line(b, "A", "100.00", qty="4")
    line(b, "A", "-25.00", qty="-1", kind=CANCEL)
    line(b, "A", "-10.00", qty="-1", kind=RETURN)
    line(b, "D", "-5.00", qty=None, kind=DISCOUNT)        # No es de ningún producto (D34).
    line(b, "POST", "8.00", kind=SHIPPING)                # Tampoco es venta (D1).
    line(b, "B", "30.00", qty="2")

    items = products(db, owner)

    assert [(p.product_ref, p.net_sales, p.units) for p in items] == [
        ("A", Decimal("65.00"), Decimal("2")), ("B", Decimal("30.00"), Decimal("2"))]
    (eur,) = summary(db, access=owner, **PERIOD).by_currency
    assert (eur.products, eur.net_sales, eur.discounts) == (2, Decimal("95.00"), Decimal("-5.00"))


def test_units_are_not_given_if_a_line_of_that_product_has_no_quantity(db, owner, batch, line):
    b = batch()
    line(b, "A", "10.00", qty=None)
    line(b, "A", "10.00", qty="1")
    line(b, "B", "5.00", qty="1")

    assert {p.product_ref: p.units for p in products(db, owner)} == {"A": None, "B": Decimal("1")}


def test_the_name_is_the_most_frequent_description_then_the_latest_then_alphabetical(
        db, owner, batch, line):
    b = batch()
    for name in ("HEART T-LIGHT", "HEART T-LIGHT", "damaged"):
        line(b, "A", "1.00", name=name, when=at(2026, 3, 5))
    line(b, "A", "1.00", name="HEART TLIGHT", when=at(2026, 3, 20))   # Más reciente, pero rara.
    line(b, "B", "1.00", name="AAA OLD", when=at(2026, 3, 5))
    line(b, "B", "1.00", name="ZZZ NEW", when=at(2026, 3, 20))        # Empate: la más reciente,
                                                                      # aunque vaya después.
    line(b, "C", "1.00", name="ZETA", when=at(2026, 3, 5))
    line(b, "C", "1.00", name="ALFA", when=at(2026, 3, 5))            # Empate total: alfabético.
    line(b, "E", "1.00", name=None)

    named = {p.product_ref: (p.product_name, p.names) for p in products(db, owner)}

    assert named == {"A": ("HEART T-LIGHT", 3), "B": ("ZZZ NEW", 2), "C": ("ALFA", 2),
                     "E": (None, 0)}


def test_ordered_by_net_sales_or_by_units(db, owner, batch, line):
    b = batch()
    line(b, "CHEAP", "10.00", qty="50")
    line(b, "DEAR", "90.00", qty="1")
    line(b, "MID", "40.00", qty="5")
    line(b, "NOQTY", "20.00", qty=None)

    by_net = [p.product_ref for p in products(db, owner)]
    by_units = [p.product_ref for p in products(db, owner, ProductOrder.UNITS)]

    assert by_net == ["DEAR", "MID", "NOQTY", "CHEAP"]
    assert by_units == ["CHEAP", "MID", "DEAR", "NOQTY"]        # Sin unidades, al final.


@pytest.mark.parametrize("order", list(ProductOrder))
def test_pages_follow_one_another_without_gaps_or_repeats(db, owner, batch, line, order):
    b = batch()
    for i, (amount, qty) in enumerate([("5.00", "3"), ("5.00", "3"), ("9.00", "1"),
                                       ("1.00", None), ("7.00", "2")]):
        line(b, f"P{i}", amount, qty=qty)
    everything = [p.product_ref for p in products(db, owner, order)]

    seen, cursor = [], None
    while True:
        page = ranking(db, access=owner, currency="EUR", order=order, limit=2, after=cursor,
                       **PERIOD)
        seen += [p.product_ref for p in page.items]
        if page.next_cursor is None:
            break
        cursor = page.next_cursor

    assert seen == everything and len(seen) == 5


def test_a_cursor_only_works_for_its_own_listing(db, owner, batch, line):
    b = batch()
    line(b, "A", "5.00")
    line(b, "B", "4.00")
    cursor = ranking(db, access=owner, currency="EUR", order=ProductOrder.NET_SALES, limit=1,
                     **PERIOD).next_cursor

    for other in ({"order": ProductOrder.UNITS}, {"order": ProductOrder.NET_SALES, "place": Place("FR")}):
        with pytest.raises(InvalidCursor):
            ranking(db, access=owner, currency="EUR", limit=1, after=cursor, **PERIOD | other)


def test_the_country_filter_limits_products_summary_and_evolution(db, owner, batch, line):
    b = batch()
    line(b, "A", "10.00", code="FR")
    line(b, "A", "99.00", code="GB")
    line(b, "B", "20.00", code=None)
    line(b, "D", "-3.00", kind=DISCOUNT, code="FR", qty=None)

    assert [(p.product_ref, p.net_sales) for p in products(db, owner, place=Place("FR"))] == [
        ("A", Decimal("10.00"))]
    assert [p.product_ref for p in products(db, owner, place=Place("none"))] == ["B"]
    (eur,) = summary(db, access=owner, place=Place("FR"), **PERIOD).by_currency
    assert (eur.products, eur.net_sales, eur.discounts) == (1, Decimal("10.00"), Decimal("-3.00"))
    series = product_evolution(db, access=owner, currency="EUR", product_ref="A", place=Place("FR"),
                               granularity=Granularity.MONTH, **PERIOD)
    assert series == [(date(2026, 3, 1), Decimal("10.00"))]


def test_lines_without_product_code_are_counted_apart(db, owner, batch, line):
    b = batch()
    line(b, None, "12.00")
    line(b, None, "-2.00", kind=DISCOUNT, qty=None)     # Ni el descuento ni el envío sin
    line(b, None, "5.00", kind=SHIPPING)                # código son ventas de producto.
    line(b, "A", "10.00")

    (eur,) = summary(db, access=owner, **PERIOD).by_currency

    assert [p.product_ref for p in products(db, owner)] == ["A"]
    assert (eur.lines_without_product, eur.net_sales_without_product) == (1, Decimal("12.00"))


def test_only_confirmed_loads_of_the_period_and_currency_count(
        db, owner, batch, line, make_company):
    line(batch(), "A", "10.00")
    line(batch(), "A", "50.00", when=at(2026, 4, 1, 0))             # 1 de abril en Madrid.
    line(batch(), "A", "7.00", currency="GBP")
    line(batch(BatchStatus.PENDING_REVIEW), "A", "30.00")
    line(batch(target=make_company("Otra")), "A", "80.00")

    assert [p.net_sales for p in products(db, owner)] == [Decimal("10.00")]
    assert [p.net_sales for p in products(db, owner, currency="GBP")] == [Decimal("7.00")]
    assert [s.currency for s in summary(db, access=owner, **PERIOD).by_currency] == ["EUR", "GBP"]


def test_the_evolution_of_a_product_fills_empty_periods_with_zero(db, owner, batch, line):
    b = batch()
    line(b, "A", "10.00", when=at(2026, 1, 15))
    line(b, "A", "-4.00", kind=RETURN, when=at(2026, 3, 2))
    line(b, "B", "99.00", when=at(2026, 2, 2))

    series = product_evolution(db, access=owner, currency="EUR", product_ref="A",
                               date_from=date(2026, 1, 1), date_to=date(2026, 3, 31),
                               granularity=Granularity.MONTH)

    assert series == [(date(2026, 1, 1), Decimal("10.00")), (date(2026, 2, 1), Decimal("0")),
                      (date(2026, 3, 1), Decimal("-4.00"))]
