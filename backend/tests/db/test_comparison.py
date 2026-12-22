"""Comparar productos (D54), categorías (D55) y regiones (D56).

Cada cifra esperada está calculada a mano a partir de las líneas del propio test.
"""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus
from app.services import categories, geography, products
from app.services.places import Place
from app.services.imports.canonical import LineType
from app.services.indicators import Granularity, summary

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
_rows = itertools.count(2)
SALE, RETURN, DISCOUNT, SHIPPING = (LineType.SALE, LineType.RETURN, LineType.DISCOUNT,
                                    LineType.SHIPPING)
QUARTER = {"date_from": date(2026, 1, 1), "date_to": date(2026, 3, 31)}
MONTH = {"granularity": Granularity.MONTH}
D = Decimal


def at(m, d=10, h=12) -> datetime:
    return datetime(2026, m, d, h, 0, tzinfo=MADRID)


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
    def add(batch, amount, *, ref="A", name=None, category=None, region=None, code="ES",
            country=None, qty="1", kind=SALE, when=None, currency="EUR", doc="F-1", customer=None):
        return make_line(batch, row=next(_rows), transaction_date=when or at(3), amount=D(amount),
                         line_type=kind, document_id=doc, customer_ref=customer, product_ref=ref,
                         product_name=name, product_category=category, region=region,
                         quantity=None if qty is None else D(qty), currency=currency,
                         country_code=code, country_label=country)
    return add


# --- Productos (D54) ---------------------------------------------------------------

def compare(db, owner, refs, **kwargs):
    return products.comparison(db, access=owner, currency="EUR", product_refs=refs,
                               **QUARTER | MONTH | kwargs)


def test_products_are_compared_over_the_same_periods_in_the_order_asked(db, owner, batch, line):
    b = batch()
    line(b, "30.00", ref="A", name="Taza", qty="3", when=at(1))
    line(b, "-10.00", ref="A", name="Taza", qty="-1", kind=RETURN)
    line(b, "60.00", ref="B", name="Libro", qty="2", when=at(2))
    line(b, "20.00", ref="C")                                 # Fuera, pero cuenta en el total.
    line(b, "-5.00", ref="A", kind=DISCOUNT, qty=None)        # No es del producto (D34).
    line(b, "7.00", ref=None)                                 # Sin código: no es de ninguno.

    b_, a = compare(db, owner, ["B", "A"])

    assert (b_.product_ref, b_.product_name, b_.net_sales, b_.units, b_.share_pct) == (
        "B", "Libro", D("60.00"), D("2"), D("60.0"))          # 60 de 100.
    assert (a.product_ref, a.net_sales, a.units, a.share_pct) == ("A", D("20.00"), D("2"), D("20.0"))
    assert a.points == [(date(2026, 1, 1), D("30.00")), (date(2026, 2, 1), D("0")),
                        (date(2026, 3, 1), D("-10.00"))]
    assert [amount for _, amount in b_.points] == [D("0"), D("60.00"), D("0")]


def test_a_product_without_sales_stays_in_the_comparison_with_zero(db, owner, batch, line):
    line(batch(), "10.00", ref="A")

    _, gone = compare(db, owner, ["A", "Z"])

    assert (gone.product_name, gone.net_sales, gone.units, gone.share_pct) == (
        None, D("0"), D("0"), D("0.0"))
    assert {amount for _, amount in gone.points} == {D("0")}


def test_compared_units_are_missing_if_any_line_has_no_quantity(db, owner, batch, line):
    b = batch()
    line(b, "10.00", ref="A", qty=None, when=at(1))
    line(b, "10.00", ref="A", qty="2", when=at(2))      # En otro mes: tampoco hay dato.

    assert [p.units for p in compare(db, owner, ["A"])] == [None]


def test_a_repeated_product_is_compared_once_and_the_country_filters(db, owner, batch, line):
    b = batch()
    line(b, "10.00", ref="A", code="FR")
    line(b, "90.00", ref="A", code="ES")

    (only,) = compare(db, owner, ["A", "A"], place=Place("FR"))

    assert (only.net_sales, only.share_pct) == (D("10.00"), D("100.0"))


def test_the_compared_name_follows_the_rule_of_the_list(db, owner, batch, line):
    b = batch()
    for name, day in (("VIEJO", 1), ("NUEVO", 20)):       # Empate: la más reciente (D35).
        line(b, "1.00", ref="A", name=name, when=at(3, day))
    for name in ("ZETA", "ALFA"):                         # Empate total: alfabético.
        line(b, "1.00", ref="B", name=name)

    assert [p.product_name for p in compare(db, owner, ["A", "B"])] == ["NUEVO", "ALFA"]


# --- Categorías (D55) ---------------------------------------------------------------

def test_each_line_counts_in_its_own_category(db, owner, batch, line):
    b = batch()
    line(b, "30.00", ref="A", category="Hogar", qty="3")
    line(b, "50.00", ref="A", category="Regalos", qty="1")    # El producto cambió de categoría.
    line(b, "-10.00", ref="B", category="Hogar", qty="-1", kind=RETURN)
    line(b, "20.00", ref="C", category=None, qty=None)
    line(b, "-4.00", ref=None, category="Hogar", kind=DISCOUNT, qty=None)
    line(b, "8.00", ref=None, category="Hogar", kind=SHIPPING)
    line(b, "5.00", category="Hogar", currency="GBP")

    eur, gbp = categories.categories(db, access=owner, **QUARTER).by_currency

    assert (eur.currency, eur.net_sales, eur.discounts) == ("EUR", D("90.00"), D("-4.00"))
    assert [(c.key, c.category, c.products, c.net_sales, c.units, c.share_pct)
            for c in eur.categories] == [
        ("label:regalos", "Regalos", 1, D("50.00"), D("1"), D("55.6")),
        ("label:hogar", "Hogar", 2, D("20.00"), D("2"), D("22.2")),
        ("none", None, 1, D("20.00"), None, D("22.2")),       # Empate: sin categoría, detrás.
    ]
    assert (gbp.currency, gbp.net_sales, gbp.discounts) == ("GBP", D("5.00"), D("0"))


def test_case_and_extra_spaces_do_not_split_a_category_but_accents_do(db, owner, batch, line):
    b = batch()
    for text in ("ÁTICO  Y JARDÍN", "Ático y jardín", "Ático y jardín", "Atico y jardin"):
        line(b, "10.00", category=text)

    (eur,) = categories.categories(db, access=owner, **QUARTER).by_currency

    assert [(c.key, c.category, c.net_sales) for c in eur.categories] == [
        ("label:ático y jardín", "Ático y jardín", D("30.00")),
        ("label:atico y jardin", "Atico y jardin", D("10.00"))]


def test_categories_are_compared_by_their_keys(db, owner, batch, line):
    b = batch()
    line(b, "30.00", category="Hogar", when=at(1))
    line(b, "5.00", category="HOGAR", when=at(1))
    line(b, "7.00", category=None, when=at(2))
    line(b, "99.00", category="Otra")

    series = categories.comparison(db, access=owner, currency="EUR",
                                   keys=["none", "label:hogar"], **QUARTER | MONTH)

    assert {key: [amount for _, amount in points] for key, points in series.items()} == {
        "none": [D("0"), D("7.00"), D("0")], "label:hogar": [D("35.00"), D("0"), D("0")]}
    assert list(series) == ["none", "label:hogar"]


def test_the_country_filters_the_categories(db, owner, batch, line):
    b = batch()
    line(b, "10.00", category="Hogar", code="FR")
    line(b, "90.00", category="Hogar", code="ES")

    (eur,) = categories.categories(db, access=owner, place=Place("FR"), **QUARTER).by_currency
    series = categories.comparison(db, access=owner, currency="EUR", keys=["label:hogar"],
                                   place=Place("FR"), **QUARTER | MONTH)

    assert eur.net_sales == D("10.00")
    assert sum(amount for _, amount in series["label:hogar"]) == D("10.00")


# --- Regiones (D56) -----------------------------------------------------------------

def test_a_region_belongs_to_its_country(db, owner, batch, line):
    b = batch()
    line(b, "60.00", code="ES", country="España", region="Córdoba", doc="F-1", customer="C1")
    line(b, "10.00", code="ES", country="Spain", region="CÓRDOBA ", doc="F-2", customer="C1")
    line(b, "-2.00", code="ES", country="Spain", region="Córdoba", kind=DISCOUNT, doc="F-2")
    line(b, "20.00", code="AR", country="Argentina", region="Córdoba", doc=None)
    line(b, "9.00", code="ES", country="España", region=None, doc="F-3")
    line(b, "3.00", code=None, country="Narnia", region="Norte", doc="F-4")

    (eur,) = geography.regions(db, access=owner, **QUARTER).by_currency

    assert eur.net_sales == D("100.00")
    assert [(r.country_key, r.country_label, r.key, r.region, r.net_sales, r.share_pct, r.orders,
             r.customers) for r in eur.regions] == [
        ("ES", None, "label:córdoba", "Córdoba", D("68.00"), D("68.0"), 2, 1),
        ("AR", None, "label:córdoba", "Córdoba", D("20.00"), D("20.0"), None, 0),
        ("ES", None, "none", None, D("9.00"), D("9.0"), 1, 0),
        ("label:Narnia", "Narnia", "label:norte", "Norte", D("3.00"), D("3.0"), 1, 0),
    ]
    # Como los países, las regiones suman las ventas netas del panel (D1).
    (panel,) = summary(db, access=owner, **QUARTER).current.by_currency
    assert panel.net_sales.value == eur.net_sales


def test_the_evolution_of_a_region_needs_its_country(db, owner, batch, line):
    b = batch()
    line(b, "60.00", code="ES", region="Córdoba", when=at(1))
    line(b, "5.00", code="ES", region="CÓRDOBA", when=at(3))
    line(b, "20.00", code="AR", region="Córdoba", when=at(1))
    line(b, "9.00", code="ES", region=None, when=at(1))

    def evolution(country, region):
        return [amount for _, amount in geography.region_evolution(
            db, access=owner, currency="EUR", country=country, region=region, **QUARTER | MONTH)]

    assert evolution("ES", "label:córdoba") == [D("60.00"), D("0"), D("5.00")]
    assert evolution("ES", "none") == [D("9.00"), D("0"), D("0")]


# --- Lo común ------------------------------------------------------------------------

def test_only_confirmed_loads_of_the_period_and_company_count(db, owner, batch, line, make_company):
    line(batch(), "10.00", category="Hogar", region="Madrid")
    line(batch(), "50.00", category="Hogar", region="Madrid", when=at(4, 1, 0))   # Fuera.
    line(batch(BatchStatus.PENDING_REVIEW), "30.00", category="Hogar", region="Madrid")
    line(batch(target=make_company("Otra")), "80.00", category="Hogar", region="Madrid")

    assert [p.net_sales for p in compare(db, owner, ["A"])] == [D("10.00")]
    assert categories.categories(db, access=owner, **QUARTER).by_currency[0].net_sales == D("10.00")
    assert geography.regions(db, access=owner, **QUARTER).by_currency[0].net_sales == D("10.00")


@pytest.mark.parametrize("key", ["", "hogar", "label:"])
def test_keys_that_are_not_from_the_list_are_rejected(db, owner, key):
    with pytest.raises(ValueError, match="categoría no es válida"):
        categories.comparison(db, access=owner, currency="EUR", keys=[key], **QUARTER | MONTH)
    with pytest.raises(ValueError, match="región no es válida"):
        geography.region_evolution(db, access=owner, currency="EUR", country="ES", region=key,
                                   **QUARTER | MONTH)
