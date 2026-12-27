"""Clientes que se están perdiendo (IMPROVEMENTS.md, mejora 9; D76).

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
    """Líneas de una carga confirmada: por defecto, una venta de 10 EUR a mediodía."""
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def add(customer, *days, amount="10.00", kind=LineType.SALE, hour=12, **extra):
        for day in days:
            row = next(rows)
            make_line(batch, row=row, line_type=kind, amount=Decimal(amount), customer_ref=customer,
                      transaction_date=datetime(day.year, day.month, day.day, hour, tzinfo=MADRID),
                      **{"document_id": f"F{row}", "currency": "EUR", "country_code": "ES"} | extra)
    add(None, END)          # Hasta aquí se cuentan los días.
    return add


def ago(*days):
    return [END - timedelta(days=d) for d in days]


@pytest.fixture
def lapsing(client, company):
    def get(**params):
        response = client.get(f"/companies/{company.id}/customers/lapsing",
                              params={"currency": "EUR"} | params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


def refs(page):
    return [item["customer_ref"] for item in page["items"]]


def test_each_customer_shows_the_figures_that_explain_why(sell, lapsing):
    # Intervalos de 10, 20 y 40 días: mediana 20. Lleva 41 sin comprar: más de 2 × 20.
    sell("ana", *ago(111, 101, 81, 41), amount="25.00")

    page = lapsing()

    (ana,) = page["items"]
    assert (ana["purchase_days"], Decimal(ana["usual_interval_days"]), ana["days_without"]) == (4, 20, 41)
    assert ana["last_purchase"] == "2025-11-20"
    assert Decimal(ana["net_sales"]) == 100
    assert (page["last_day"], page["total"], page["next_cursor"]) == ("2025-12-31", 1, None)
    assert set(page["definitions"]) == {"lapsing", "usual_interval", "days_without", "net_sales"}


@pytest.mark.parametrize("days, enters", [
    ((81, 61, 41), True), ((80, 60, 40), False),            # Más del doble de 20, no el doble justo.
    ((75, 60, 31), False), ((74, 59, 45), True),            # Medianas de 22 y 14,5 días.
    ((36, 33, 30), True), ((35, 32, 29), False),            # Al menos 30 días sin comprar.
    ((90, 60), False),                                      # Solo dos compras.
    ((382, 373, 364), True), ((383, 374, 365), False),      # Menos de 12 meses.
])
def test_the_limits_of_the_rule(sell, lapsing, days, enters):
    sell("ana", *ago(*days))
    assert refs(lapsing()) == (["ana"] if enters else [])


def test_several_orders_on_a_day_are_one_purchase(sell, lapsing):
    sell("un día", *ago(60, 60, 60))                        # Tres pedidos, un solo día.
    sell("dos días", *ago(90, 60, 60))
    sell("tres días", *ago(100, 80, 80, 80, 60))            # Cada 20, no cada 0.

    page = lapsing()

    assert refs(page) == ["tres días"]
    assert Decimal(page["items"][0]["usual_interval_days"]) == 20
    assert page["items"][0]["purchase_days"] == 3


def test_the_days_are_those_of_the_company_timezone(sell, lapsing):
    sell("ana", *ago(80, 60, 40))
    sell("ana", *ago(80), hour=0)                           # En UTC, aún el día anterior.
    assert refs(lapsing()) == []


def test_only_sales_are_purchases(sell, lapsing):
    sell("ana", *ago(100, 80, 60))
    sell("ana", *ago(5), kind=LineType.RETURN, amount="-3.00")
    sell("beto", *ago(100, 80))
    sell("beto", *ago(60), kind=LineType.CANCELLATION, amount="-3.00")

    page = lapsing()

    assert refs(page) == ["ana"]
    # La devolución es posterior a su última compra: no resta de lo que gastaba.
    assert Decimal(page["items"][0]["net_sales"]) == 30


def test_the_spending_is_of_the_twelve_months_up_to_the_last_purchase(sell, lapsing):
    last = date(2025, 10, 15)
    sell("ana", date(2025, 9, 25), date(2025, 10, 5), last)
    sell("ana", date(2024, 10, 16), amount="100.00")        # Dentro.
    sell("ana", date(2024, 10, 15), amount="1000.00")       # Doce meses justos: fuera.
    sell("ana", last, amount="-4.00", kind=LineType.DISCOUNT)
    sell("ana", last, amount="7.00", kind=LineType.SHIPPING)

    (ana,) = lapsing()["items"]

    assert Decimal(ana["net_sales"]) == 126
    assert ana["purchase_days"] == 5                        # El ritmo mira toda la historia.


def test_the_pages_go_from_more_to_less_spending(sell, lapsing, client, company):
    for customer, amount in (("c", "20.00"), ("b", "50.00"), ("a", "20.00"), ("d", "1.00")):
        sell(customer, *ago(100, 80, 60), amount=amount)

    first = lapsing(limit=2)
    second = lapsing(limit=2, cursor=first["next_cursor"])

    assert (refs(first), refs(second)) == (["b", "a"], ["c", "d"])
    assert first["total"] == second["total"] == 4
    assert second["next_cursor"] is None
    # El cursor es de esta lista: no vale para otra moneda.
    other = client.get(f"/companies/{company.id}/customers/lapsing",
                       params={"currency": "USD", "cursor": first["next_cursor"]})
    assert other.status_code == 422


def test_a_place_counts_only_its_purchases(sell, lapsing):
    sell("ana", *ago(100, 80, 60))
    sell("ana", *ago(3), country_code="FR")                 # Sigue comprando, pero en Francia.

    assert refs(lapsing()) == []
    assert refs(lapsing(country="ES")) == ["ana"]


def test_each_currency_has_its_own_list(sell, lapsing):
    sell("ana", *ago(100, 80, 60), currency="USD")
    assert refs(lapsing()) == []
    assert refs(lapsing(currency="USD")) == ["ana"]


def test_a_company_without_sales_has_an_empty_list(lapsing):
    page = lapsing()
    assert (page["last_day"], page["total"], page["items"]) == (None, 0, [])


@pytest.mark.parametrize("params, expected", [
    ({}, ["bea", "ana"]),                                                   # Más gasto.
    ({"direction": "asc"}, ["ana", "bea"]),
    ({"order": "customer"}, ["ana", "bea"]),
    ({"order": "days_without"}, ["bea", "ana"]),                            # 45 y 41 días.
    ({"order": "usual_interval"}, ["ana", "bea"]),                          # 20 y 10 días.
    ({"order": "purchase_days"}, ["ana", "bea"]),                           # 4 y 3 días.
    ({"order": "last_purchase", "direction": "asc"}, ["bea", "ana"]),
])
def test_the_list_by_any_column(sell, lapsing, params, expected):
    sell("ana", *ago(111, 101, 81, 41))
    sell("bea", *ago(65, 55, 45), amount="100.00")

    first = lapsing(limit=1, **params)
    second = lapsing(limit=1, cursor=first["next_cursor"], **params)

    assert refs(first) + refs(second) == expected
    assert second["next_cursor"] is None
