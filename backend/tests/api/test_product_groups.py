"""Productos que sostienen el negocio (IMPROVEMENTS.md, mejora 29; D82).

Cada caso está calculado a mano.
"""

import itertools
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

PERIOD = {"date_from": "2025-01-01", "date_to": "2025-12-31", "currency": "EUR"}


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

    def add(product, amount, kind=LineType.SALE, **extra):
        make_line(batch, row=next(rows), line_type=kind, amount=Decimal(amount),
                  transaction_date=datetime(2025, 6, 1, 12, tzinfo=timezone.utc),
                  **{"product_ref": product, "currency": "EUR", "country_code": "ES"} | extra)
    return add


@pytest.fixture
def get(client, company):
    def call(path="", **params):
        response = client.get(f"/companies/{company.id}/products{path}", params=PERIOD | params)
        assert response.status_code == 200, response.text
        return response.json()
    return call


def figures(result):
    return {g["group"]: (g["products"], Decimal(g["products_pct"]), Decimal(g["net_sales"]),
                         Decimal(g["share_pct"])) for g in result["groups"]}


def catalogue(sell):
    for product, amount in (("P1", "500"), ("P2", "300"), ("P3", "100"), ("P4", "60"), ("P5", "40")):
        sell(product, amount)
    sell("CERO", "10")
    sell("CERO", "-10", LineType.RETURN)
    sell("NEG", "-5", LineType.RETURN)
    sell(None, "-100", LineType.DISCOUNT)       # No es de ningún producto (D34).


def test_the_cuts_at_80_and_95_percent(sell, get):
    catalogue(sell)

    result = get("/groups")

    # A: 800 de 1.000; B: 100 + 60; C: 40. El catálogo son los 7 productos.
    assert figures(result) == {"a": (2, Decimal("28.6"), 800, 80), "b": (2, Decimal("28.6"), 160, 16),
                               "c": (1, Decimal("14.3"), 40, 4)}
    assert (result["products"], result["excluded_products"]) == (7, 2)
    assert Decimal(result["excluded_net_sales"]) == -5
    assert set(result["definitions"]) == {"groups", "share", "excluded"}


def test_the_product_that_crosses_a_cut_goes_to_the_group_above(sell, get):
    for product, amount in (("P1", "500"), ("P2", "400"), ("P3", "60"), ("P4", "40")):
        sell(product, amount)
    # P2 pasa del 50 % al 90 %: A. P3 empieza en el 90 %: B. P4 empieza en el 96 %: C.
    items = get()["items"]

    assert [(i["product_ref"], i["abc_group"]) for i in items] == [
        ("P1", "a"), ("P2", "a"), ("P3", "b"), ("P4", "c")]


def test_the_list_can_show_one_group(sell, get):
    catalogue(sell)

    first = get(group="a", limit=1)
    second = get(group="a", limit=1, cursor=first["next_cursor"])

    assert [i["product_ref"] for i in first["items"] + second["items"]] == ["P1", "P2"]
    assert second["next_cursor"] is None
    assert [i["abc_group"] for i in get(order="name")["items"]].count(None) == 2    # CERO y NEG.


def test_a_place_and_a_currency_have_their_own_groups(sell, get):
    sell("P1", "100")
    sell("P2", "900", country_code="FR")
    sell("P3", "900", currency="GBP")

    assert figures(get("/groups", country="ES"))["a"] == (1, 100, 100, 100)
    assert get("/groups")["products"] == 2


def test_without_products_there_are_no_groups(get):
    result = get("/groups")

    assert (result["products"], result["groups"], result["excluded_products"]) == (0, [], 0)
