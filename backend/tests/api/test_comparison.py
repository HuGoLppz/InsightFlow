"""Endpoints de comparar productos, categorías y regiones (D54 a D56).

El cálculo se prueba en tests/db/test_comparison.py."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role

pytestmark = pytest.mark.db

MARCH = {"date_from": "2026-03-01", "date_to": "2026-03-31"}


@pytest.fixture
def base(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)       # Basta con poder consultar.
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, (ref, amount, category, region) in enumerate([
            ("A", "75.00", "Hogar", "Madrid"), ("B", "25.00", None, None)], start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, 5, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), document_id=f"F-{row}", quantity=Decimal(1),
                  currency="EUR", product_ref=ref, product_category=category, country_code="ES",
                  region=region)
    return f"/companies/{company.id}"


def test_compare_products(client, base):
    response = client.get(f"{base}/products/comparison",
                          params=MARCH | {"currency": "EUR", "product_ref": ["B", "A"]})

    assert response.status_code == 200
    body = response.json()
    assert [(p["product_ref"], Decimal(p["net_sales"]), p["share_pct"]) for p in body["products"]] == [
        ("B", Decimal("25"), "25.0"), ("A", Decimal("75"), "75.0")]
    assert body["products"][0]["points"][0]["period_start"] == "2026-03-01"
    assert set(body["definitions"]) == {"net_sales", "units", "share"}


def test_list_and_compare_categories(client, base):
    body = client.get(f"{base}/categories", params=MARCH).json()
    keys = [c["key"] for c in body["by_currency"][0]["categories"]]
    assert keys == ["label:hogar", "none"]
    assert set(body["definitions"]) >= {"category", "net_sales", "units", "products", "share"}

    response = client.get(f"{base}/categories/comparison",
                          params=MARCH | {"currency": "EUR", "category": keys})
    assert response.status_code == 200
    assert [(c["key"], Decimal(c["points"][0]["net_sales"])) for c in response.json()["categories"]] == [
        ("label:hogar", Decimal("75")), ("none", Decimal("25"))]


def test_list_regions_and_the_evolution_of_one(client, base):
    body = client.get(f"{base}/regions", params=MARCH).json()
    region = body["by_currency"][0]["regions"][0]
    assert (region["country_key"], region["key"], region["region"]) == ("ES", "label:madrid", "Madrid")
    assert set(body["definitions"]) >= {"region", "net_sales", "share", "orders", "customers"}

    response = client.get(f"{base}/regions/evolution", params=MARCH | {
        "currency": "EUR", "country": region["country_key"], "region": region["key"]})
    assert response.status_code == 200
    assert Decimal(response.json()["points"][0]["net_sales"]) == Decimal("75")


@pytest.mark.parametrize("path, params", [
    ("products/comparison", {"product_ref": list("ABCDEF")}),
    ("products/comparison", {}),
    ("categories/comparison", {"category": [f"label:{c}" for c in "abcdef"]}),
])
def test_one_to_five_are_compared(client, base, path, params):
    assert client.get(f"{base}/{path}", params=MARCH | {"currency": "EUR"} | params).status_code == 422


@pytest.mark.parametrize("path, params, message", [
    ("categories/comparison", {"category": "hogar"}, "categoría no es válida"),
    ("regions/evolution", {"country": "ES", "region": "madrid"}, "región no es válida"),
    ("products/comparison", {"product_ref": "A", "date_from": "2020-01-01", "granularity": "day"},
     "más de 1000 puntos"),
])
def test_bad_requests_are_explained(client, base, path, params, message):
    response = client.get(f"{base}/{path}", params=MARCH | {"currency": "EUR"} | params)
    assert response.status_code == 422
    assert message in response.json()["detail"]
