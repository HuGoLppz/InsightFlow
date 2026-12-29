"""Endpoints del análisis de productos (D34, D35). El cálculo se prueba en
tests/db/test_products.py."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

MARCH = {"date_from": "2026-03-01", "date_to": "2026-03-31"}


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)       # Basta con poder consultar.
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, (ref, name, amount, qty, kind, code) in enumerate([
            ("85123A", "WHITE HANGING HEART", "100.00", "10", LineType.SALE, "GB"),
            ("85123A", "WHITE HANGING HEART", "-20.00", "-2", LineType.RETURN, "GB"),
            ("22423", "REGENCY CAKESTAND", "60.00", "2", LineType.SALE, "FR"),
            ("D", "Discount", "-5.00", None, LineType.DISCOUNT, "GB")], start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, 10, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), document_id="F-1", product_ref=ref, product_name=name,
                  quantity=None if qty is None else Decimal(qty), currency="EUR",
                  country_code=code, line_type=kind)
    return company


def test_the_summary_says_what_stays_out_of_the_list(client, company):
    response = client.get(f"/companies/{company.id}/products/summary", params=MARCH)

    assert response.status_code == 200
    body = response.json()
    (eur,) = body["by_currency"]
    assert eur["products"] == 2
    assert Decimal(eur["net_sales"]) == Decimal("140.00")
    assert Decimal(eur["discounts"]) == Decimal("-5.00")
    assert set(body["definitions"]) >= {"net_sales", "units", "name", "discounts"}


def test_the_list_by_units_and_its_pages(client, company):
    url = f"/companies/{company.id}/products"
    first = client.get(url, params=MARCH | {"currency": "EUR", "order": "units", "limit": 1})

    assert first.status_code == 200
    (item,) = first.json()["items"]
    assert (item["product_ref"], item["product_name"], item["names"], Decimal(item["units"]),
            Decimal(item["net_sales"])) == ("85123A", "WHITE HANGING HEART", 1, Decimal("8"),
                                            Decimal("80.00"))
    second = client.get(url, params=MARCH | {"currency": "EUR", "order": "units", "limit": 1,
                                             "cursor": first.json()["next_cursor"]})
    assert [i["product_ref"] for i in second.json()["items"]] == ["22423"]
    assert second.json()["next_cursor"] is None


def test_the_list_of_one_country(client, company):
    response = client.get(f"/companies/{company.id}/products",
                          params=MARCH | {"currency": "EUR", "country": "FR"})

    assert [i["product_ref"] for i in response.json()["items"]] == ["22423"]


def test_the_evolution_of_one_product(client, company):
    response = client.get(f"/companies/{company.id}/products/evolution",
                          params=MARCH | {"currency": "EUR", "product_ref": "85123A",
                                          "granularity": "month"})

    assert response.status_code == 200
    assert [(p["period_start"], Decimal(p["net_sales"])) for p in response.json()["points"]] == [
        ("2026-03-01", Decimal("80.00"))]


def test_the_evolution_brings_the_figures_of_the_product_and_its_model(client, company, make_batch,
                                                                       make_line):
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, (month, model, amount) in enumerate([(3, "Camiseta", 30), (3, "camiseta ", 10),
                                                  (2, "Camiseta", 20), (3, "Falda", 5),
                                                  (1, "Camiseta", 1)], 2):
        make_line(batch, row=row, product_ref="T-M", product_name="Camiseta M", product_model=model,
                  amount=Decimal(amount), quantity=Decimal(1), currency="EUR",
                  transaction_date=datetime(2026, month, 5, 12, tzinfo=timezone.utc))

    def ask(ref, **params):
        return client.get(f"/companies/{company.id}/products/evolution",
                          params=MARCH | {"currency": "EUR", "product_ref": ref} | params).json()

    found = ask("T-M", compare="previous")
    # El periodo anterior empieza en enero, después de la primera venta: se puede comparar.
    assert (found["product_name"], Decimal(found["net_sales"]), Decimal(found["units"])) == (
        "Camiseta M", 45, 3)
    assert found["share_pct"] is not None
    # El modelo con el que más se ha vendido, en cualquier fecha.
    assert (found["model_key"], found["model"]) == ("label:camiseta", "Camiseta")
    assert Decimal(found["compared"]["previous"]) == 20
    plain = ask("85123A")
    assert (plain["model_key"], plain["model"], plain["compared"], plain["comparison"]) == (
        None, None, None, None)


@pytest.mark.parametrize("path, params, message", [
    ("", {"currency": "EUR", "cursor": "basura"}, "cursor no es válido"),
    ("", {"currency": "EUR", "order": "precio"}, "Orden"),
    ("/evolution", {"currency": "EUR"}, "Falta «Producto»"),
    ("/summary", {"country": "label:"}, "país"),
])
def test_bad_requests_are_explained_in_spanish(client, company, path, params, message):
    response = client.get(f"/companies/{company.id}/products{path}", params=MARCH | params)

    assert response.status_code == 422
    assert message in str(response.json()["detail"])
