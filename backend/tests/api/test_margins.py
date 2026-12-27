"""Márgenes en los análisis (D79): coste, margen y margen en %, con su cobertura.

Cada cifra esperada está calculada a mano a partir de las líneas del propio test:
ventas netas 100 + 50 − 20 + 30 = 160; con coste 100 − 20 + 30 = 110; coste 60 − 12 + 10 = 58.
"""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import event

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

MARCH = {"date_from": "2026-03-01", "date_to": "2026-03-31"}
# importe, coste, tipo, producto, categoría, tienda
LINES = [("100.00", "60.00", LineType.SALE, "A", "Té", "Centro"),
         ("50.00", None, LineType.SALE, "B", "Café", "Norte"),
         ("-20.00", "-12.00", LineType.RETURN, "A", "Té", "Centro"),
         ("30.00", "10.00", LineType.SALE, "C", "Té", None)]


@pytest.fixture
def make_company_with(db, dev_user, make_company, join, make_batch, make_line):
    def make(lines, name="Tienda Centro"):
        company = make_company(name)
        join(dev_user, company, Role.OWNER)
        batch = make_batch(company)
        batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
        batch.profile_snapshot = {"columns": {"store": "Tienda"}}
        for row, (amount, cost, kind, product, category, store) in enumerate(lines, start=2):
            make_line(batch, row=row, amount=Decimal(amount), line_type=kind,
                      cost_amount=None if cost is None else Decimal(cost),
                      transaction_date=datetime(2026, 3, 2, 12, tzinfo=timezone.utc),
                      document_id=f"F-{row}", quantity=Decimal(1), product_ref=product,
                      product_name=product, product_category=category, store=store,
                      currency="EUR")
        return company
    return make


@pytest.fixture
def company(make_company_with):
    return make_company_with(LINES)


@pytest.fixture
def plain(make_company_with):
    return make_company_with([(a, None, *rest) for a, _, *rest in LINES], "Sin costes")


def get(client, company, path, **params):
    response = client.get(f"/companies/{company.id}/{path}", params=MARCH | params)
    assert response.status_code == 200, response.text
    return response.json()


def figures(margin):
    def number(value):
        return None if value is None else Decimal(value)
    return (number(margin["cost"]), number(margin["margin"]), number(margin["margin_pct"]),
            number(margin["coverage_pct"]))


TOTAL = (Decimal("58"), Decimal("52"), Decimal("47.3"), Decimal("68.7"))
STORE_CENTRO = (Decimal("48"), Decimal("32"), Decimal("40.0"), Decimal("100"))


def test_the_panel_reads_the_totals_without_walking_the_lines(client, db, company):
    statements = []

    def spy(conn, cursor, statement, *args):
        statements.append(statement)

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", spy)
    try:
        body = get(client, company, "indicators")
    finally:
        event.remove(engine, "before_cursor_execute", spy)

    (eur,) = body["margins"]
    assert (eur["currency"], eur["previous"]) == ("EUR", None)
    assert figures(eur["current"]) == TOTAL
    assert "margin" in body["definitions"]
    assert not any("sales_lines" in statement for statement in statements)


def test_the_panel_of_one_store_and_its_evolution(client, company):
    (eur,) = get(client, company, "indicators", store="label:centro")["margins"]
    assert figures(eur["current"]) == STORE_CENTRO

    (series,) = get(client, company, "indicators/evolution", granularity="month")["series"]
    assert figures(series["points"][0]["margin"]) == TOTAL


def test_products_with_their_margin_and_ordered_by_it(client, company):
    body = get(client, company, "products", currency="EUR", order="margin")

    assert [(p["product_ref"], *figures(p["margin"])) for p in body["items"]] == [
        ("A", *STORE_CENTRO),
        ("C", Decimal("10"), Decimal("20"), Decimal("66.7"), Decimal("100")),
        ("B", None, None, None, Decimal("0"))]
    assert "coste" in body["items"][2]["margin"]["reason"]
    (eur,) = get(client, company, "products/summary")["by_currency"]
    assert figures(eur["margin"]) == TOTAL


def test_categories_and_stores(client, company):
    (eur,) = get(client, company, "categories")["by_currency"]
    assert figures(eur["margin"]) == TOTAL
    # Té: ventas 100 − 20 + 30 = 110, todas con coste; margen 110 − 58 = 52.
    assert figures(eur["categories"][0]["margin"]) == (
        Decimal("58"), Decimal("52"), Decimal("47.3"), Decimal("100"))

    (eur,) = get(client, company, "origins", dimension="store")["by_currency"]
    assert figures(eur["margin"]) == TOTAL
    margins = {o["key"]: figures(o["margin"]) for o in eur["origins"]}
    assert margins["label:centro"] == STORE_CENTRO
    assert margins["label:norte"] == (None, None, None, Decimal("0"))


@pytest.mark.parametrize("uncosted, available", [("50.00", True), ("50.01", False)])
def test_the_margin_needs_half_of_the_sales_with_cost(client, make_company_with, uncosted,
                                                      available):
    company = make_company_with([("50.00", "20.00", LineType.SALE, "A", "Té", None),
                                 (uncosted, None, LineType.SALE, "B", "Té", None)])

    (eur,) = get(client, company, "indicators")["margins"]

    assert eur["current"]["available"] is available
    assert (eur["current"]["margin"] is not None) is available


def test_without_any_cost_nothing_changes(client, plain):
    body = get(client, plain, "indicators")
    assert body["margins"] is None and "margin" not in body["definitions"]
    (series,) = get(client, plain, "indicators/evolution", granularity="month")["series"]
    assert series["points"][0]["margin"] is None
    (eur,) = get(client, plain, "products/summary")["by_currency"]
    assert eur["margin"] is None
    assert get(client, plain, "products", currency="EUR")["items"][0]["margin"] is None
    (eur,) = get(client, plain, "categories")["by_currency"]
    assert eur["margin"] is None and eur["categories"][0]["margin"] is None
    (eur,) = get(client, plain, "origins", dimension="store")["by_currency"]
    assert eur["margin"] is None and eur["origins"][0]["margin"] is None


@pytest.mark.parametrize("table", ["products", "categories"])
def test_the_export_carries_cost_and_margin_only_when_there_are(client, company, plain, table):
    def header(target):
        response = client.get(f"/companies/{target.id}/{table}/export",
                              params=MARCH | {"currency": "EUR"})
        assert response.status_code == 200, response.text
        return response.content.decode("utf-8-sig").splitlines()

    assert "Coste" not in header(plain)[0] and "Margen" not in header(plain)[0]
    with_costs = header(company)
    for title in ("Coste", "Margen", "Margen (%)", "Ventas con coste (%)"):
        assert title in with_costs[0]
