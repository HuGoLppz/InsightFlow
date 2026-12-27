"""Ordenar las listas por cualquier columna (mejora 35, T55): en los dos sentidos, por
páginas, con desempate estable y lo que no tiene dato siempre al final. Calculado a mano."""

import itertools
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
PERIOD = {"date_from": "2026-03-01", "date_to": "2026-03-31", "currency": "EUR"}


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def add(day, amount, ref, name, quantity, document, customer):
        make_line(batch, row=next(rows), line_type=LineType.SALE, amount=Decimal(amount),
                  transaction_date=datetime(2026, 3, day, 12, tzinfo=MADRID), product_ref=ref,
                  product_name=name, quantity=None if quantity is None else Decimal(quantity),
                  document_id=document, customer_ref=customer, currency="EUR", country_code="ES")

    add(5, "100.00", "P-b", "Beta", "1", "F-1", "c1")
    add(6, "50.00", "P-a", "alfa", None, "F-2", "c1")       # Sin unidades.
    add(7, "50.00", "P-c", None, "3", "F-3", "c1")          # Sin nombre.
    add(8, "10.00", None, None, "1", None, "c1")            # Sin documento ni producto.
    return company


def walk(client, company, path, field, **params):
    """Todas las páginas, de una en una: así se prueba el cursor en cada salto."""
    seen, cursor = [], None
    while True:
        response = client.get(f"/companies/{company.id}{path}",
                              params=PERIOD | params | {"limit": 1} | ({"cursor": cursor} if cursor else {}))
        assert response.status_code == 200, response.text
        seen += [item[field] for item in response.json()["items"]]
        cursor = response.json()["next_cursor"]
        if cursor is None:
            return seen


@pytest.mark.parametrize("params, expected", [
    ({}, ["P-b", "P-a", "P-c"]),                                    # Como hasta ahora.
    ({"direction": "asc"}, ["P-a", "P-c", "P-b"]),                  # Empate por código.
    ({"order": "units"}, ["P-c", "P-b", "P-a"]),                    # Sin unidades, al final…
    ({"order": "units", "direction": "asc"}, ["P-b", "P-c", "P-a"]),    # …en los dos sentidos.
    ({"order": "name"}, ["P-a", "P-b", "P-c"]),                     # Sin mayúsculas.
    ({"order": "name", "direction": "desc"}, ["P-b", "P-a", "P-c"]),
])
def test_the_products_by_any_column(client, company, params, expected):
    assert walk(client, company, "/products", "product_ref", **params) == expected
    assert walk(client, company, "/customers/products", "product_ref", customer="c1", **params) == expected


@pytest.mark.parametrize("params, expected", [
    ({}, ["F-3", "F-2", "F-1", None]),                              # Como hasta ahora.
    ({"order": "date", "direction": "asc"}, ["F-1", "F-2", "F-3", None]),
    ({"order": "document"}, ["F-1", "F-2", "F-3", None]),
    ({"order": "document", "direction": "desc"}, ["F-3", "F-2", "F-1", None]),
    ({"order": "net_sales", "direction": "asc"}, [None, "F-2", "F-3", "F-1"]),
    ({"order": "units"}, ["F-3", None, "F-1", "F-2"]),
    ({"order": "lines", "direction": "asc"}, [None, "F-1", "F-2", "F-3"]),
    ({"order": "kind"}, ["F-1", "F-2", "F-3", None]),               # Todos pedidos; sin tipo, al final.
])
def test_the_documents_of_a_customer_by_any_column(client, company, params, expected):
    assert walk(client, company, "/customers/documents", "document_id", customer="c1",
                **params) == expected


@pytest.mark.parametrize("path, params", [
    ("/products", {"order": "precio"}), ("/products", {"direction": "arriba"}),
    ("/customers/documents", {"customer": "c1", "order": "nombre"}),
])
def test_an_unknown_order_is_rejected(client, company, path, params):
    response = client.get(f"/companies/{company.id}{path}", params=PERIOD | params)
    assert response.status_code == 422
    assert "Orden" in response.text or "Sentido" in response.text


def test_a_cursor_of_one_direction_does_not_serve_the_other(client, company):
    url = f"/companies/{company.id}/products"
    cursor = client.get(url, params=PERIOD | {"limit": 1}).json()["next_cursor"]
    response = client.get(url, params=PERIOD | {"direction": "asc", "cursor": cursor})
    assert response.status_code == 422
