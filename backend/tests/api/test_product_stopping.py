"""Productos que se están parando (IMPROVEMENTS.md, mejora 28; D83): la regla de D76.

Cada caso está calculado a mano. El último día con ventas de la empresa es el 31/12/2025.
"""

import itertools
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
END = date(2025, 12, 31)


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)
    return company


@pytest.fixture
def sell(db, company, make_batch, make_line):
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def add(product, *days, amount="10.00", kind=LineType.SALE, **extra):
        for day in days:
            make_line(batch, row=next(rows), line_type=kind, amount=Decimal(amount),
                      transaction_date=datetime(day.year, day.month, day.day, 12, tzinfo=MADRID),
                      **{"product_ref": product, "currency": "EUR", "country_code": "ES"} | extra)
    add(None, END)          # Hasta aquí se cuentan los días.
    return add


def ago(*days):
    return [END - timedelta(days=d) for d in days]


@pytest.fixture
def stopping(client, company):
    def get(**params):
        response = client.get(f"/companies/{company.id}/products/stopping",
                              params={"currency": "EUR"} | params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


def refs(page):
    return [item["product_ref"] for item in page["items"]]


def test_each_product_shows_the_figures_that_explain_why(sell, stopping):
    # Intervalos de 10, 20 y 40 días: mediana 20. Lleva 41 sin venderse: más de 2 × 20.
    sell("TAZA", *ago(111, 101, 81, 41), amount="25.00", product_name="Taza roja")
    sell("TAZA", *ago(30), amount="-5.00", kind=LineType.RETURN)    # No es una venta.

    page = stopping()

    (taza,) = page["items"]
    assert (taza["product_name"], taza["sale_days"], Decimal(taza["usual_interval_days"]),
            taza["days_without"], taza["last_sale"]) == ("Taza roja", 4, 20, 41, "2025-11-20")
    assert Decimal(taza["net_sales"]) == 100
    assert (page["last_day"], page["total"], page["next_cursor"]) == ("2025-12-31", 1, None)
    assert set(page["definitions"]) == {"stopping", "usual_interval", "days_without", "net_sales"}


@pytest.mark.parametrize("days, enters", [
    ((81, 61, 41), True), ((80, 60, 40), False),        # Más del doble de 20, no el doble justo.
    ((32, 31, 30), True), ((31, 30, 29), False),        # Al menos 30 días.
    ((61, 41), False),                                  # Solo 2 días de venta.
])
def test_the_limits_of_the_rule(sell, stopping, days, enters):
    sell("P", *ago(*days))

    assert refs(stopping()) == (["P"] if enters else [])


def test_after_twelve_months_it_is_no_longer_stopping(sell, stopping):
    sell("A", date(2024, 12, 29), date(2024, 12, 30), date(2024, 12, 31))   # Justo 12 meses.
    sell("B", date(2024, 12, 30), date(2024, 12, 31), date(2025, 1, 1))

    assert refs(stopping()) == ["B"]


def test_the_pages_go_from_more_to_less_net_sales_or_by_name(sell, stopping):
    sell("A", *ago(81, 61, 41), product_name="Zapato")
    sell("B", *ago(81, 61, 41), amount="50.00", product_name="abrigo")
    # Una venta de hace más de 12 meses antes de la última no suma.
    sell("A", *ago(41 + 400), amount="900.00")

    first = stopping(limit=1)
    second = stopping(limit=1, cursor=first["next_cursor"])

    assert (refs(first) + refs(second), first["total"], second["total"]) == (["B", "A"], 2, 2)
    assert refs(stopping(order="name")) == ["B", "A"]
    assert refs(stopping(order="name", direction="desc")) == ["A", "B"]


def test_a_place_and_a_currency_have_their_own_list(sell, stopping):
    sell("ES", *ago(81, 61, 41))
    sell("FR", *ago(81, 61, 41), country_code="FR")
    sell("GB", *ago(81, 61, 41), currency="GBP")

    assert refs(stopping(country="FR")) == ["FR"]
    assert refs(stopping()) == ["ES", "FR"]


def test_a_company_without_sales_has_an_empty_list(stopping):
    page = stopping()

    assert (page["last_day"], page["total"], page["items"]) == (None, 0, [])
