"""El buscador y la página de un pedido (mejora 26, D87). Calculado a mano."""

import itertools
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import delete, func, select

from app.models import BatchStatus, Role, ImportedLine, SearchEntry
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)
    return company


@pytest.fixture
def load(db, company, make_batch, make_line):
    """Una carga nueva; devuelve cómo añadirle líneas."""
    batches = itertools.count(1)

    def new(status=BatchStatus.CONFIRMED):
        batch = make_batch(company, content=f"carga {next(batches)}".encode())
        batch.status = status
        if status is BatchStatus.CONFIRMED:
            batch.confirmed_at = datetime.now(timezone.utc)
        rows = itertools.count(2)

        def add(amount="10.00", day=10, **values):
            values = {"line_type": LineType.SALE, "currency": "EUR", "document_id": "F-1"} | values
            return make_line(batch, row=next(rows), amount=Decimal(amount),
                             transaction_date=datetime(2026, 3, day, 12, tzinfo=MADRID), **values)
        add.batch = batch
        return add
    return new


@pytest.fixture
def search(client, company):
    def get(q):
        response = client.get(f"/companies/{company.id}/search", params={"q": q})
        assert response.status_code == 200, response.text
        return response.json()
    return get


def test_customers_products_and_orders_what_starts_with_the_text_first(load, search):
    add = load()
    for i, ref in enumerate(["XAB", "ab1", "AB2", "zab", "ab3", "ab4", "otro"]):
        add(customer_ref=ref, document_id=f"N-{i}")
    add(product_ref="P1", product_name="Cabo azul", document_id="ab-77")
    add(product_ref="AB-9", product_name="Silla", document_id="X-ab")

    found = search("ab")

    # Primero lo que empieza por «ab»; dentro, por orden alfabético y sin mayúsculas. Cinco.
    assert [c["customer_ref"] for c in found["customers"]] == ["ab1", "AB2", "ab3", "ab4", "XAB"]
    assert found["customers"][0]["currency"] == "EUR"
    assert [(p["product_ref"], p["product_name"]) for p in found["products"]] == [
        ("AB-9", "Silla"), ("P1", "Cabo azul")]
    assert [(o["document_id"], o["loads"]) for o in found["orders"]] == [("ab-77", 1), ("X-ab", 1)]


def test_the_wildcards_of_like_are_plain_text(load, search):
    add = load()
    add(customer_ref="100%", document_id="a_1")
    add(customer_ref="1000", document_id="ab1")
    add(customer_ref="c\\d", document_id="z")

    assert [c["customer_ref"] for c in search("0%")["customers"]] == ["100%"]
    assert [o["document_id"] for o in search("a_")["orders"]] == ["a_1"]
    assert [c["customer_ref"] for c in search("c\\")["customers"]] == ["c\\d"]


def test_a_product_is_named_with_its_most_frequent_name(load, search):
    add = load()
    add(product_ref="P1", product_name="Taza roja")
    add(product_ref="P1", product_name="TAZA")
    add(product_ref="P1", product_name="TAZA")

    # Se encuentra por cualquiera de sus nombres y se enseña con el más frecuente (D35).
    assert [p["product_name"] for p in search("roja")["products"]] == ["TAZA"]


def test_only_confirmed_loads_and_sales_orders(load, search, db):
    load(BatchStatus.PENDING_REVIEW)(customer_ref="pendiente", document_id="pend-1")
    add = load()
    add("-5.00", line_type=LineType.RETURN, document_id="pend-devolucion")

    found = search("pend")

    assert found == {"customers": [], "products": [], "orders": []}


def test_what_is_reverted_is_no_longer_found(load, search, db):
    add = load()
    add(customer_ref="ana", product_ref="ANA-1")
    assert search("ana")["customers"]

    db.execute(delete(ImportedLine).where(ImportedLine.import_batch_id == add.batch.id))

    assert db.scalar(select(func.count()).select_from(SearchEntry)) == 0


@pytest.mark.parametrize("q", ["a", " a ", "", "x" * 101])
def test_the_text_needs_at_least_two_characters(client, company, q):
    response = client.get(f"/companies/{company.id}/search", params={"q": q})
    assert response.status_code == 422
    assert "Búsqueda" in response.text or "2 caracteres" in response.text


# --- El pedido -----------------------------------------------------------------

def test_an_order_with_its_lines_and_totals_by_currency(client, company, load):
    add = load()
    add("30.00", customer_ref="ana", product_ref="P1", product_name="Taza", quantity=Decimal(3),
        unit_price=Decimal(10))
    add("-10.00", day=11, line_type=LineType.RETURN, customer_ref="ana", product_ref="P1",
        quantity=Decimal(-1))
    add("4.50", line_type=LineType.SHIPPING, customer_ref="ana")
    add("7.00", currency="GBP", customer_ref="ana")
    add("99.00", document_id="F-2")

    body = client.get(f"/companies/{company.id}/orders", params={"number": "F-1"}).json()

    (order,) = body["loads"]
    assert (body["number"], order["file_name"], order["batch_id"]) == (
        "F-1", "ventas.csv", str(add.batch.id))
    assert (order["date"], order["customers"]) == ("2026-03-10", ["ana"])
    assert len(order["lines"]) == 4
    assert (order["lines"][0]["product_name"], Decimal(order["lines"][0]["amount"])) == ("Taza", 30)
    # Ventas netas (D1): 30 - 10. El envío va aparte.
    assert [(t["currency"], Decimal(t["net_sales"]), Decimal(t["other"])) for t in order["totals"]] \
        == [("EUR", 20, Decimal("4.50")), ("GBP", 7, 0)]


def test_the_same_number_in_two_loads_is_not_mixed(client, company, load, search):
    load()("30.00")
    load()("5.00", day=12)

    body = client.get(f"/companies/{company.id}/orders", params={"number": "F-1"}).json()

    assert [Decimal(o["totals"][0]["net_sales"]) for o in body["loads"]] == [30, 5]
    assert [o["loads"] for o in search("F-1")["orders"]] == [2]


@pytest.mark.parametrize("number", ["F-9", "f-1", "R-1"])
def test_an_order_that_is_not_a_confirmed_sale_is_not_found(client, company, load, number):
    add = load()
    add()
    add("-1.00", line_type=LineType.RETURN, document_id="R-1")

    response = client.get(f"/companies/{company.id}/orders", params={"number": number})

    assert response.status_code == 404
