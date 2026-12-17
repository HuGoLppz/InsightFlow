"""Endpoints de clientes nuevos y recurrentes (D37). El cálculo se prueba en
tests/db/test_new_customers.py."""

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
    for row, (month, day, amount, customer) in enumerate([
            (2, 10, "40.00", "A"), (3, 5, "120.00", "A"), (3, 3, "50.00", "B")], start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, month, day, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), document_id=f"F-{row}", quantity=Decimal(1),
                  currency="EUR", customer_ref=customer)
    return company


def test_the_summary_gives_both_groups_the_history_and_the_definitions(client, company):
    response = client.get(f"/companies/{company.id}/new-customers", params=MARCH)

    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "Europe/Madrid"
    (eur,) = body["by_currency"]
    assert (eur["currency"], eur["history_from"], eur["history_days"], eur["short_history"]) == (
        "EUR", "2026-02-10", 19, True)
    assert (eur["new"]["customers"], eur["new"]["share_pct"], Decimal(eur["new"]["net_sales"]),
            eur["new"]["net_sales_share_pct"]) == (1, "50.0", Decimal("50.00"), "29.4")
    assert (eur["returning"]["customers"], Decimal(eur["returning"]["net_sales"])) == (
        1, Decimal("120.00"))
    assert set(body["definitions"]) >= {"new", "returning", "net_sales_share", "history"}


def test_the_evolution_of_one_currency(client, company):
    response = client.get(f"/companies/{company.id}/new-customers/evolution",
                          params={"date_from": "2026-02-01", "date_to": "2026-03-31",
                                  "currency": "EUR", "granularity": "month"})

    assert response.status_code == 200
    body = response.json()
    assert (body["currency"], body["granularity"]) == ("EUR", "month")
    assert body["points"] == [
        {"period_start": "2026-02-01", "new_customers": 1, "returning_customers": 0},
        {"period_start": "2026-03-01", "new_customers": 1, "returning_customers": 1}]


@pytest.mark.parametrize("path, params, message", [
    ("", {"date_from": "2026-03-31", "date_to": "2026-03-01"}, "es anterior a su inicio"),
    ("/evolution", MARCH | {"currency": "EUR", "granularity": "day", "date_from": "2020-01-01"},
     "más de 1000 puntos"),
])
def test_wrong_periods_are_explained(client, company, path, params, message):
    response = client.get(f"/companies/{company.id}/new-customers{path}", params=params)

    assert response.status_code == 422
    assert message in str(response.json()["detail"])
