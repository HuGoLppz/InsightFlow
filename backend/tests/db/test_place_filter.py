"""Filtro por país y región en todos los análisis (InsightFlow.md §7.3, D67).

Con filtro, cada análisis se calcula solo con las ventas de ese lugar. Cada cifra
esperada está calculada a mano a partir de las líneas del propio test.
"""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus
from app.services import (categories, customer_distribution, geography, indicators, new_customers,
                          products, rfm, segmentation)
from app.services.imports.canonical import LineType
from app.services.indicators import Granularity
from app.services.places import Place

pytestmark = pytest.mark.db

_rows = itertools.count(2)
MARCH = {"date_from": date(2026, 3, 1), "date_to": date(2026, 3, 31)}
SPAIN, FRANCE = Place("ES"), Place("FR")
MADRID = Place("ES", "label:madrid")


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def line(db, make_batch, make_line, company):
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    db.flush()

    def add(amount, *, day=(2026, 3, 10), code="ES", region=None, kind=LineType.SALE, doc=None,
            qty="1", customer=None, product="A", currency="EUR"):
        row = next(_rows)
        return make_line(batch, row=row, transaction_date=datetime(*day, 12, tzinfo=timezone.utc),
                         amount=Decimal(amount), line_type=kind, document_id=doc or f"F-{row}",
                         quantity=None if qty is None else Decimal(qty), customer_ref=customer,
                         product_ref=product, country_code=code, region=region, currency=currency)
    return add


def block(result):
    (only,) = result.by_currency
    return only


# --- El lugar -------------------------------------------------------------------

@pytest.mark.parametrize("country, region, message", [
    ("", None, "país"), ("label:", None, "país"), ("ES", "madrid", "región"),
    (None, "label:madrid", "país"),
])
def test_a_place_that_does_not_exist_is_rejected(country, region, message):
    with pytest.raises(ValueError, match=message):
        Place(country, region)


# --- Panel ----------------------------------------------------------------------

def test_the_panel_of_a_place_only_counts_its_lines(db, owner, line):
    line("100.00", region="Madrid", doc="F-1", qty="4")
    line("-30.00", region="MADRID ", kind=LineType.RETURN, doc="F-1", qty="-1")
    line("20.00", region="Sevilla", doc="F-2", qty="2")
    line("7.00", region="Madrid", kind=LineType.SHIPPING, doc="F-1", qty=None)
    line("500.00", code="FR", doc="F-3", qty="9")

    def figures(place):
        b = block(indicators.summary(db, access=owner, place=place, **MARCH).current)
        return (b.net_sales.value, b.orders.value, b.units.value, b.average_order_value.value)

    assert figures(SPAIN) == (Decimal("90.00"), 2, Decimal("5"), Decimal("45.00"))
    assert figures(MADRID) == (Decimal("70.00"), 1, Decimal("3"), Decimal("70.00"))


def test_without_a_place_the_lines_and_the_precomputed_totals_agree(db, owner, line):
    line("100.00", doc="F-1", qty="4")
    line("-30.00", kind=LineType.RETURN, doc="F-1", qty="-1")
    line("5.00", kind=LineType.SHIPPING, qty=None)

    total = indicators.summary(db, access=owner, **MARCH).current
    spain = indicators.summary(db, access=owner, place=SPAIN, **MARCH).current

    assert spain == total


def test_the_panel_of_a_place_compares_when_the_company_has_history(db, owner, line):
    # Francia empieza en marzo, pero la empresa ya tenía datos: el periodo anterior es 0.
    line("10.00", day=(2026, 1, 1))
    line("80.00", code="FR")

    result = indicators.summary(db, access=owner, place=FRANCE, **MARCH)

    assert result.previous is not None
    assert result.previous.by_currency == []


def test_the_evolution_of_a_place(db, owner, line):
    line("10.00", day=(2026, 3, 1))
    line("500.00", day=(2026, 3, 2), code="FR")

    (eur,) = indicators.evolution(db, access=owner, granularity=Granularity.MONTH, place=SPAIN,
                                  **MARCH)

    assert eur.points == [(date(2026, 3, 1), Decimal("10.00"))]
    assert indicators.evolution(db, access=owner, granularity=Granularity.MONTH,
                                place=Place("IT"), **MARCH) == []


# --- Clientes -------------------------------------------------------------------

def test_the_rfm_of_a_place_only_counts_its_purchases(db, owner, line):
    line("100.00", customer="C1")
    line("900.00", customer="C1", code="FR")
    line("50.00", customer="C2", code="FR")

    spain = rfm.customers(db, access=owner, currency="EUR", place=SPAIN, **MARCH).items

    assert [(c.customer_ref, c.frequency, c.monetary) for c in spain] == [("C1", 1, Decimal("100"))]
    assert block(rfm.summary(db, access=owner, place=SPAIN, **MARCH)).customers == 1
    assert block(rfm.summary(db, access=owner, place=FRANCE, **MARCH)).customers == 2


def test_segments_their_customers_and_the_distribution_follow_the_place(db, owner, line):
    for i in range(6):
        line(f"{10 * (i + 1)}.00", customer=f"C{i}", day=(2026, 3, 1 + i))
        line("999.00", customer=f"X{i}", code="FR")

    args = {"access": owner, "currency": "EUR", "place": SPAIN, **MARCH}
    listed = segmentation.segment_customers(db, **args).items

    assert segmentation.segments(db, **args).segmentation.customers == 6
    assert {c.customer_ref for c in listed} == {f"C{i}" for i in range(6)}
    assert customer_distribution.distribution(db, **args).customers == 6


def test_a_new_customer_of_a_place_bought_there_for_the_first_time(db, owner, line):
    # C1 ya era cliente en España: en Francia es nuevo; en la empresa, recurrente.
    line("10.00", customer="C1", day=(2025, 1, 10))
    line("20.00", customer="C1", code="FR")

    def groups(place):
        b = block(new_customers.summary(db, access=owner, **MARCH, **place))
        return b.new.customers, b.returning.customers

    assert groups({"place": FRANCE}) == (1, 0)
    assert groups({}) == (0, 1)
    (point,) = new_customers.evolution(db, access=owner, currency="EUR", place=FRANCE,
                                       granularity=Granularity.MONTH, **MARCH)
    assert (point.new_customers, point.returning_customers) == (1, 0)


def test_the_history_of_new_customers_is_the_one_of_the_company(db, owner, line):
    # Que en Francia no se vendiera antes se sabe: hay datos de la empresa desde 2025.
    line("10.00", customer="C1", day=(2025, 1, 10))
    line("20.00", customer="C2", code="FR")

    france = block(new_customers.summary(db, access=owner, place=FRANCE, **MARCH))

    assert france.history_from == date(2025, 1, 10)
    assert not france.short_history


# --- Productos ------------------------------------------------------------------

def test_products_and_categories_can_be_limited_to_a_region(db, owner, line):
    line("10.00", region="Madrid", product="A")
    line("20.00", region="Sevilla", product="B")

    args = {"access": owner, "place": MADRID, **MARCH}

    assert [p.product_ref for p in products.ranking(db, currency="EUR", **args).items] == ["A"]
    assert block(products.summary(db, **args)).net_sales == Decimal("10.00")
    assert block(categories.categories(db, **args)).net_sales == Decimal("10.00")


def test_the_figures_of_a_region_are_the_ones_of_the_countries_screen(db, owner, line):
    line("10.00", region="Madrid")
    line("3.00", region=None)
    line("20.00", region="Madrid", code="FR")

    listed = {(r.country_key, r.key): r.net_sales
              for r in block(geography.regions(db, access=owner, **MARCH)).regions}

    for (country, region), net in listed.items():
        filtered = indicators.summary(db, access=owner, place=Place(country, region), **MARCH)
        assert block(filtered.current).net_sales.value == net
