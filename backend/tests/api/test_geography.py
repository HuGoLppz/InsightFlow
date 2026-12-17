"""Endpoints de ventas por país (D36). El cálculo se prueba en tests/db/test_geography.py."""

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
    for row, (day, amount, code, label) in enumerate([
            (2, "100.00", "IE", "EIRE"), (3, "50.00", None, "Channel Islands"),
            (16, "-30.00", "IE", "Ireland")], start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, day, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), document_id=f"F-{row}", quantity=Decimal(1),
                  currency="EUR", country_code=code, country_label=label,
                  line_type=LineType.SALE if amount[0] != "-" else LineType.RETURN)
    return company


def test_the_list_gives_each_country_with_its_key_and_the_definitions(client, company):
    response = client.get(f"/companies/{company.id}/countries", params=MARCH)

    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "Europe/Madrid"
    (eur,) = body["by_currency"]
    assert Decimal(eur["net_sales"]) == Decimal("120.00")
    assert [(c["key"], c["country_code"], c["country_label"], Decimal(c["net_sales"]),
             c["share_pct"]) for c in eur["countries"]] == [
        ("IE", "IE", None, Decimal("70.00"), "58.3"),
        ("label:Channel Islands", None, "Channel Islands", Decimal("50.00"), "41.7"),
    ]
    assert set(body["definitions"]) >= {"country", "net_sales", "share", "orders", "customers"}


def test_the_evolution_of_one_country(client, company):
    response = client.get(f"/companies/{company.id}/countries/evolution",
                          params=MARCH | {"currency": "EUR", "country": "IE",
                                          "granularity": "month"})

    assert response.status_code == 200
    body = response.json()
    assert body["granularity"] == "month"
    assert [(p["period_start"], Decimal(p["net_sales"])) for p in body["points"]] == [
        ("2026-03-01", Decimal("70.00"))]


@pytest.mark.parametrize("params, message", [
    (MARCH | {"currency": "EUR", "country": "label:"}, "país"),
    ({"date_from": "2026-03-31", "date_to": "2026-03-01", "currency": "EUR", "country": "IE"},
     "anterior a su inicio"),
    ({"date_from": "2020-01-01", "date_to": "2026-03-31", "currency": "EUR", "country": "IE",
      "granularity": "day"}, "más de 1000 puntos"),
])
def test_bad_requests_are_explained(client, company, params, message):
    response = client.get(f"/companies/{company.id}/countries/evolution", params=params)

    assert response.status_code == 422
    assert message in response.json()["detail"]
