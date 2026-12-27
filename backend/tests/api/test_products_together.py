"""Productos que se compran juntos (IMPROVEMENTS.md, mejora 10; D84).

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
    """Un pedido (o ninguno, con `order=None`) con esos productos."""
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def add(order, *products, kind=LineType.SALE, **extra):
        for product in products:
            make_line(batch, row=next(rows), line_type=kind, amount=Decimal("1"),
                      document_id=order, product_ref=product,
                      transaction_date=datetime(2025, 6, 1, 12, tzinfo=timezone.utc),
                      **{"currency": "EUR", "country_code": "ES",
                         "product_name": f"Nombre {product}"} | extra)
    return add


@pytest.fixture
def together(client, company):
    def get(product="X", **params):
        response = client.get(f"/companies/{company.id}/products/together",
                              params=PERIOD | {"product": product} | params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


def shop(sell):
    """100 pedidos. X está en 40; Y en 40 (20 con X); Z en 19 con X; W en los 100."""
    for n in range(100):
        products = ["W"]
        if n < 40:
            products += ["X", "X"]          # Dos líneas del mismo pedido cuentan una vez.
        if 20 <= n < 60:
            products.append("Y")
        if n < 19:
            products.append("Z")
        sell(f"P{n}", *products)


def test_the_pairs_of_twenty_orders_or_more_by_lift(sell, together):
    shop(sell)

    result = together()

    assert (result["orders"], result["product_orders"], result["min_orders"]) == (100, 40, 20)
    # Y: 20 de 40 pedidos (50 %); juntos 20 × 100 / (40 × 40) = 1,25 veces lo esperable.
    # W: 40 de 40 (100 %); 40 × 100 / (40 × 100) = 1. Z solo coincide en 19.
    assert [(i["product_ref"], i["product_name"], i["orders_together"],
             Decimal(i["confidence_pct"]), Decimal(i["lift"])) for i in result["items"]] == [
        ("Y", "Nombre Y", 20, 50, Decimal("1.25")), ("W", "Nombre W", 40, 100, 1)]
    assert set(result["definitions"]) == {"orders", "confidence", "lift"}
    assert result["lines_without_order"] == 0


def test_only_sales_with_an_order_number_count(sell, together):
    shop(sell)
    sell("A1", "X", "Z", kind=LineType.RETURN)      # No es una venta.
    sell(None, "X", "Z")
    sell("G1", "X", "Z", currency="GBP")

    result = together()

    assert (result["orders"], result["product_orders"], result["lines_without_order"]) == (100, 40, 2)
    assert [i["product_ref"] for i in result["items"]] == ["Y", "W"]


def test_without_order_numbers_there_is_nothing_to_compare(sell, together):
    sell(None, "X", "Y")

    result = together()

    assert (result["orders"], result["product_orders"], result["items"],
            result["lines_without_order"]) == (0, 0, [], 2)


def test_a_place_counts_only_its_orders(sell, together):
    shop(sell)
    sell("F1", "X", "Y", country_code="FR")

    assert together(country="FR")["orders"] == 1
    assert together(country="ES")["orders"] == 100
