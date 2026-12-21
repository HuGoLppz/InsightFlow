"""Endpoints del RFM (Etapa 5, D28). El cálculo se prueba en tests/db/test_rfm.py."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role

pytestmark = pytest.mark.db

MARCH = {"date_from": "2026-03-01", "date_to": "2026-03-31"}


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)       # Basta con poder consultar.
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, (customer, day, amount) in enumerate(
            [("C-1", 2, "100.00"), ("C-2", 20, "40.00"), ("C-3", 31, "60.00"), (None, 5, "9.00")],
            start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, day, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), document_id=f"F-{row}", customer_ref=customer,
                  quantity=Decimal(1), currency="EUR")
    return company


def test_the_summary_gives_each_currency_with_its_score_groups_and_definitions(client, company):
    response = client.get(f"/companies/{company.id}/rfm", params=MARCH)

    assert response.status_code == 200
    body = response.json()
    assert (body["timezone"], body["date_from"], body["date_to"]) == (
        "Europe/Madrid", "2026-03-01", "2026-03-31")
    (eur,) = body["by_currency"]
    assert (eur["currency"], eur["available"], eur["customers"]) == ("EUR", True, 3)
    assert (eur["lines_without_customer"], Decimal(eur["net_sales_without_customer"])) == (
        1, Decimal("9.00"))
    # Cobertura (D29): 200 de 209 en ventas netas, 3 de 4 líneas.
    assert (Decimal(eur["net_sales_with_customer_pct"]), Decimal(eur["lines_with_customer_pct"]),
            eur["coverage_warning"], eur["coverage_note"]) == (Decimal("95.7"), Decimal("75.0"), None, None)
    # n = 3. 40: p = 0 → 1; 60: p = 1 → 2; 100: p = 2 → 4.
    assert [(g["score"], g["customers"]) for g in eur["monetary"]] == [
        (1, 1), (2, 1), (3, 0), (4, 1), (5, 0)]
    assert Decimal(eur["monetary"][3]["min"]) == Decimal("100.00")
    assert eur["monetary"][2]["min"] is None
    assert set(body["definitions"]) >= {"recency", "frequency", "monetary", "score", "customers",
                                        "coverage"}


def test_the_customers_come_in_pages_with_their_measures_and_scores(client, company):
    url = f"/companies/{company.id}/rfm/customers"

    first = client.get(url, params=MARCH | {"currency": "EUR", "limit": 2})
    second = client.get(url, params=MARCH | {"currency": "EUR", "limit": 2,
                                              "cursor": first.json()["next_cursor"]})

    assert first.status_code == second.status_code == 200
    c1, c2 = first.json()["items"]
    assert c1 == {"customer_ref": "C-1", "last_purchase": "2026-03-02", "recency_days": 29,
                  "frequency": 1, "monetary": c1["monetary"], "r_score": 1, "f_score": 1,
                  "m_score": 4}
    assert Decimal(c1["monetary"]) == Decimal("100.00")
    assert c2["customer_ref"] == "C-2"
    assert [c["customer_ref"] for c in second.json()["items"]] == ["C-3"]
    assert second.json()["next_cursor"] is None


@pytest.mark.parametrize("path, params", [
    ("/rfm", {"date_from": "2026-03-31", "date_to": "2026-03-01"}),
    ("/rfm/customers", {"date_from": "2026-03-31", "date_to": "2026-03-01", "currency": "EUR"}),
    ("/rfm/customers", MARCH | {"currency": "EUR", "cursor": "no-es-un-cursor"}),
    ("/rfm/customers", MARCH | {"currency": "EUR", "limit": 0}),
    ("/rfm/customers", MARCH | {"currency": "EUR", "limit": 1001}),
    ("/rfm/customers", MARCH),                                      # Falta la moneda.
], ids=["periodo-al-reves", "clientes-periodo-al-reves", "cursor", "limite-0", "limite-1001",
        "sin-moneda"])
def test_wrong_requests_are_rejected(client, company, path, params):
    response = client.get(f"/companies/{company.id}{path}", params=params)
    assert response.status_code == 422


# --- Distribución (D50 y D51) ----------------------------------------------------

def test_the_distribution_gives_value_and_activity_with_definitions(client, company):
    response = client.get(f"/companies/{company.id}/rfm/distribution",
                          params=MARCH | {"currency": "EUR"})

    assert response.status_code == 200
    body = response.json()
    assert (body["currency"], body["available"], body["reason"], body["customers"]) == (
        "EUR", True, None, 3)
    assert body["value"] == [] and "al menos 10 clientes" in body["value_reason"]
    assert (body["orders"][0]["customers"], Decimal(body["orders"][0]["net_sales"])) == (
        3, Decimal("200.00"))
    assert (body["recency"][-1]["min"], body["recency"][-1]["max"]) == (366, None)
    assert set(body["definitions"]) == {"value", "orders", "recency"}


def test_without_rfm_the_distribution_gives_the_reason(client, company):
    url = f"/companies/{company.id}/rfm/distribution"

    other = client.get(url, params=MARCH | {"currency": "USD"}).json()
    # Solo el día 5: la única venta no tiene cliente (cobertura del 0 %, D29).
    uncovered = client.get(url, params={"currency": "EUR", "date_from": "2026-03-05",
                                        "date_to": "2026-03-05"}).json()

    assert (other["available"], other["orders"]) == (False, [])
    assert "USD" in other["reason"]
    assert uncovered["available"] is False and "50 %" in uncovered["reason"]


@pytest.mark.parametrize("params", [
    MARCH, {"date_from": "2026-03-31", "date_to": "2026-03-01", "currency": "EUR"},
], ids=["sin-moneda", "periodo-al-reves"])
def test_wrong_distribution_requests_are_rejected(client, company, params):
    assert client.get(f"/companies/{company.id}/rfm/distribution",
                      params=params).status_code == 422
