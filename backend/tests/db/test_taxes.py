"""Resumen de impuestos por periodo, país y tipo (D101).

Cada cifra esperada está calculada a mano a partir de las líneas del propio test.
"""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

from app.models import BatchStatus
from app.services import indicators, taxes
from app.services.imports.canonical import LineType
from app.services.imports.persistence import save_import
from app.services.imports.profile import load_profile
from app.services.places import Place
from app.services.taxes import TaxGranularity

pytestmark = pytest.mark.db

BACKEND = Path(__file__).resolve().parents[2]
YEAR = {"date_from": date(2026, 1, 1), "date_to": date(2026, 12, 31)}
_rows = itertools.count(2)


@pytest.fixture
def owner(make_company, access_to):
    return access_to(make_company("Tienda Centro"))


@pytest.fixture
def line(db, make_batch, make_line, owner):
    from app.models import Company
    batch = make_batch(db.get(Company, owner.company_id))
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)

    def add(amount, tax=None, rate=None, *, when=datetime(2026, 3, 10, 12, tzinfo=timezone.utc),
            kind=LineType.SALE, **values):
        return make_line(batch, row=next(_rows), amount=D(amount), line_type=kind,
                         tax_amount=None if tax is None else D(tax),
                         tax_rate=None if rate is None else D(rate), transaction_date=when,
                         **{"currency": "EUR", "country_code": "ES", "document_id": "F-1",
                            "quantity": D(1)} | values)
    return add


def figures(rows):
    return [(r.country_code, r.rate, r.base, r.tax, r.total) for r in rows]


def panel(db, owner, **place):
    current = indicators.summary(db, access=owner, place=Place(**place), **YEAR).current
    return {c.currency: c.net_sales.value for c in current.by_currency}


def test_from_the_example_file_by_month_and_by_quarter(db, owner, tmp_path):
    save_import(db, access=owner, storage=tmp_path,
                path=BACKEND / "sample-data" / "examples" / "tienda_impuestos_cases.csv",
                profile=load_profile(BACKEND / "tests" / "fixtures"
                                     / "tienda_impuestos_profile.json"))

    (euros,) = taxes.summary(db, access=owner, **YEAR).by_currency

    # Al 21 %: 100 − 10 devueltos = 90, con 21 − 2,10 = 18,90 de impuesto.
    assert (euros.base, euros.tax, euros.total) == (D("115"), D("20.90"), D("135.90"))
    assert (euros.untaxed, euros.net_sales) == (D("50"), D("165"))
    assert {"EUR": euros.net_sales} == panel(db, owner)
    assert [(r.rate, r.base, r.tax, r.total) for r in euros.rates] == [
        (D("21"), D("90"), D("18.90"), D("108.90")), (D("10"), D("20"), D("2"), D("22")),
        (D("0"), D("5"), D("0"), D("5"))]
    january, february, april = euros.periods
    assert [p.start for p in euros.periods] == [date(2026, 1, 1), date(2026, 2, 1), date(2026, 4, 1)]
    assert figures(january.rows) == [("ES", D("21"), D("90"), D("18.90"), D("108.90")),
                                     ("ES", D("10"), D("20"), D("2"), D("22"))]
    assert (january.base, january.tax, january.total, january.untaxed) == (
        D("110"), D("20.90"), D("130.90"), D("0"))
    # El libro no trae impuesto: no es un 0 %, y va aparte.
    assert february.rows == []
    assert [(u.country_code, u.net_sales) for u in february.untaxed_rows] == [("FR", D("50"))]
    # Un 0 % escrito en el archivo sí es un tipo.
    assert [(r.country_key, *f[1:]) for r, f in zip(april.rows, figures(april.rows))] == [
        ("none", D("0"), D("5"), D("0"), D("5"))]

    (euros,) = taxes.summary(db, access=owner, granularity=TaxGranularity.QUARTER,
                             **YEAR).by_currency
    first, second = euros.periods
    assert (first.start, second.start) == (date(2026, 1, 1), date(2026, 4, 1))
    assert (first.base, first.untaxed, second.base) == (D("110"), D("50"), D("5"))


def test_a_tax_without_its_rate_is_apart_and_never_deduced(db, owner, line):
    line("100", "21")                       # Sería un 21 %, pero nadie lo dice.
    line("50", "10.50", "21")
    line("20", None, "21")                  # Dice el tipo, pero no se sabe el impuesto.

    (euros,) = taxes.summary(db, access=owner, **YEAR).by_currency

    assert figures(euros.periods[0].rows) == [("ES", D("21"), D("50"), D("10.50"), D("60.50")),
                                              ("ES", None, D("100"), D("21"), D("121"))]
    assert euros.untaxed == D("20")


def test_what_is_undone_subtracts_and_shipping_is_apart(db, owner, line):
    line("100", "21", "21")
    line("-30", "-6.30", "21", kind=LineType.RETURN)
    line("-10", "-2.10", "21", kind=LineType.CANCELLATION)
    line("-5", "-1.05", "21", kind=LineType.DISCOUNT)
    line("4", "0.84", "21", kind=LineType.SHIPPING)
    line("9", "1.89", "21", kind=LineType.FEE)

    (euros,) = taxes.summary(db, access=owner, **YEAR).by_currency

    assert (euros.base, euros.tax) == (D("55"), D("11.55"))
    assert (euros.shipping, euros.shipping_tax) == (D("4"), D("0.84"))
    assert {"EUR": euros.net_sales} == panel(db, owner)

    line("6", kind=LineType.SHIPPING)       # De este no se sabe el impuesto.
    (euros,) = taxes.summary(db, access=owner, **YEAR).by_currency
    assert (euros.shipping, euros.shipping_tax) == (D("10"), None)


def test_each_currency_country_and_filter(db, owner, line):
    line("10", "2.10", "21")
    line("40", "8", "20", country_code="FR", store="Web")
    line("7", "0.70", "10", country_code=None, country_label="Channel Islands")
    line("30", "5.70", "19", currency="CHF")

    francs, euros = taxes.summary(db, access=owner, **YEAR).by_currency

    assert (francs.currency, francs.base, euros.currency, euros.base) == (
        "CHF", D("30"), "EUR", D("57"))
    assert [r.country_key for r in euros.periods[0].rows] == ["FR", "ES", "label:Channel Islands"]
    (web,) = taxes.summary(db, access=owner, place=Place(store="label:web"), **YEAR).by_currency
    assert {"EUR": web.net_sales} == {"EUR": D("40")} == panel(db, owner, store="label:web")


def test_the_month_is_that_of_the_company(db, owner, line):
    # 00:30 del 1 de abril en Madrid: segundo trimestre.
    line("10", "2.10", "21", when=datetime(2026, 3, 31, 22, 30, tzinfo=timezone.utc))

    for granularity in TaxGranularity:
        (euros,) = taxes.summary(db, access=owner, granularity=granularity, **YEAR).by_currency
        assert [p.start for p in euros.periods] == [date(2026, 4, 1)]


def test_without_sales_there_is_nothing(db, owner):
    assert taxes.summary(db, access=owner, **YEAR).by_currency == []
