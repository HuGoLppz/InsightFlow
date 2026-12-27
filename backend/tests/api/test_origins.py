"""Endpoints de ventas por tienda, canal y vendedor (D80). El cálculo: tests/db/test_origins.py."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import BatchStatus, CompanyMembership, Role

pytestmark = pytest.mark.db

MARCH = {"date_from": "2026-03-01", "date_to": "2026-03-31"}


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)       # Basta con poder consultar.
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    batch.profile_snapshot = {"columns": {"store": "Tienda"}}
    for row, (amount, store) in enumerate([("75.00", "Centro"), ("25.00", None)], start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, 2, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), document_id=f"F-{row}", quantity=Decimal(2),
                  customer_ref="C1", currency="EUR", store=store)
    return company


def test_the_list_gives_each_store_with_its_key_and_the_definitions(client, company):
    response = client.get(f"/companies/{company.id}/origins", params=MARCH | {"dimension": "store"})

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["dimension"], body["timezone"]) == ("store", "Europe/Madrid")
    (eur,) = body["by_currency"]
    assert Decimal(eur["net_sales"]) == Decimal("100.00")
    assert [(o["key"], o["name"], Decimal(o["net_sales"]), o["share_pct"], o["orders"],
             Decimal(o["units"]), Decimal(o["average_order_value"]), o["customers"])
            for o in eur["origins"]] == [
        ("label:centro", "Centro", Decimal("75"), "75.0", 1, Decimal("2"), Decimal("75"), 1),
        ("none", None, Decimal("25"), "25.0", 1, Decimal("2"), Decimal("25"), 1)]
    assert set(body["definitions"]) == {"origin", "net_sales", "share", "orders", "units",
                                        "average_order_value", "customers"}
    assert "Sin tienda" in body["definitions"]["origin"]


def test_the_values_to_filter_by(client, company):
    response = client.get(f"/companies/{company.id}/origins/values")

    assert response.status_code == 200, response.text
    assert response.json() == {"dimensions": [{"dimension": "store", "values": [
        {"key": "label:centro", "name": "Centro"}, {"key": "none", "name": None}]}]}


@pytest.mark.parametrize("params, message", [
    (MARCH, "Falta «Dimensión»."),
    (MARCH | {"dimension": "country"}, "Dimensión"),
    (MARCH | {"dimension": "store", "store": "centro"}, "la tienda no es válida"),
    ({"dimension": "store", "date_from": "2026-03-31", "date_to": "2026-03-01"},
     "anterior a su inicio"),
])
def test_bad_requests_are_explained(client, company, params, message):
    response = client.get(f"/companies/{company.id}/origins", params=params)

    assert response.status_code == 422
    assert message in str(response.json()["detail"])


def test_the_export_has_one_row_per_store(client, db, company):
    db.scalar(select(CompanyMembership)).role = Role.ANALYST      # Para exportar.
    db.flush()
    response = client.get(f"/companies/{company.id}/origins/export",
                          params=MARCH | {"dimension": "store", "currency": "EUR"})

    assert response.status_code == 200, response.text
    assert "tiendas" in response.headers["content-disposition"]
    header, *rows = response.content.decode("utf-8-sig").splitlines()
    assert header == ("Tienda;Ventas netas;Peso (%);Pedidos;Unidades;Importe medio;Clientes;"
                      "Moneda")
    assert [row.split(";")[0] for row in rows] == ["Centro", "Sin tienda"]
