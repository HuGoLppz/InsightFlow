"""Resumen de varias empresas (D110)."""

import time
from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.models import Alert, BatchStatus, Role
from app.services import company_overview, indicators

pytestmark = pytest.mark.db

URL = "/companies/overview"


@pytest.fixture
def company(db, dev_user, make_company, join):
    def add(name, role=Role.OWNER):
        company = make_company(name)
        join(dev_user, company, role)
        db.commit()
        return company
    return add


@pytest.fixture
def load(db, make_batch, make_line):
    """Carga y confirma ventas de 2026: `[(mes, día, importe, moneda)]`, un pedido cada una."""
    def add(company, sales):
        batch = make_batch(company, content=f"{company.id}{sales}".encode())
        for row, (month, day, amount, currency) in enumerate(sales, start=2):
            make_line(batch, row, transaction_date=datetime(2026, month, day, 12, tzinfo=timezone.utc),
                      amount=Decimal(amount), currency=currency, document_id=f"F-{row}")
        batch.status = BatchStatus.CONFIRMED
        batch.confirmed_at = datetime(2026, 4, 5, 9, 30, tzinfo=timezone.utc)
        db.commit()
        return batch
    return add


def overview(client):
    response = client.get(URL)
    assert response.status_code == 200, response.text
    return {item["name"]: item for item in response.json()}


def test_each_company_with_its_last_complete_month(client, db, company, load):
    shop = company("Tienda", Role.READER)
    load(shop, [(2, 1, "200", "EUR"), (2, 28, "100", "EUR"), (3, 2, "400", "EUR"), (3, 31, "50", "EUR"),
                (3, 31, "7", "GBP"), (4, 3, "999", "EUR")])
    db.add(Alert(company_id=shop.id, kind="no_data", period=date(2026, 4, 3), data={}))
    db.commit()

    item = overview(client)["Tienda"]

    assert (item["month"], item["last_day"], item["unread_alerts"]) == ("2026-03-01", "2026-04-03", 1)
    assert item["last_load_at"].startswith("2026-04-05T09:30")
    eur, gbp = item["by_currency"]
    assert (eur["currency"], Decimal(eur["net_sales"]), eur["orders"]["value"]) == ("EUR", 450, 2)
    assert Decimal(eur["change"]["value"]) == 50                    # 450 frente a 300.
    assert (gbp["currency"], Decimal(gbp["net_sales"]), gbp["change"]["available"]) == ("GBP", 7, False)


def test_without_a_month_before_it_says_why_there_is_no_change(client, company, load):
    shop = company("Tienda")
    load(shop, [(3, 1, "10", "EUR"), (3, 31, "10", "EUR")])

    item = overview(client)["Tienda"]

    assert item["month"] == "2026-03-01" and "no cubren" in item["comparison_unavailable_reason"]
    assert item["by_currency"][0]["change"]["available"] is False


def test_companies_without_sales_or_without_a_complete_month(client, company, load):
    company("Vacía")
    load(company("Nueva"), [(3, 10, "10", "EUR")])

    data = overview(client)

    assert (data["Vacía"]["month"], data["Vacía"]["last_day"], data["Vacía"]["by_currency"]) == (None, None, [])
    assert (data["Nueva"]["month"], data["Nueva"]["last_day"]) == (None, "2026-03-10")


def test_nothing_of_a_company_of_others_and_each_one_inside_its_own_context(
        client, db, company, load, make_company, make_user, join, monkeypatch):
    mine = [company("Mía A"), company("Mía B")]
    foreign = make_company("Ajena")
    join(make_user("otra@example.com"), foreign, Role.OWNER)
    for owned in (*mine, foreign):
        load(owned, [(2, 1, "777.77", "EUR"), (2, 28, "1", "EUR"), (3, 1, "1", "EUR"), (3, 31, "1", "EUR")])
    seen = []

    def spy(session, *, access, **kwargs):
        inside, role = session.execute(text(
            "SELECT current_setting('app.company_id'), current_user")).one()
        seen.append((inside == str(access.company_id), role))
        return real(session, access=access, **kwargs)

    real = indicators.summary
    monkeypatch.setattr(company_overview.indicators, "summary", spy)

    response = client.get(URL)

    assert [item["name"] for item in response.json()] == ["Mía A", "Mía B"]
    assert "Ajena" not in response.text and str(foreign.id) not in response.text
    assert seen == [(True, "insightflow_app")] * 2
    assert db.execute(text("SELECT current_user")).scalar() != "insightflow_app"


def test_no_total_between_companies(client, company, load):
    for name in ("Uno", "Dos"):
        load(company(name), [(3, 1, "10", "EUR"), (3, 31, "10", "EUR")])

    response = client.get(URL).json()

    assert isinstance(response, list) and len(response) == 2


def test_thirty_companies_answer_within_a_second(client, company, load):
    for number in range(30):
        load(company(f"Empresa {number:02}"), [
            (month, day, "10", "EUR") for month in (1, 2, 3) for day in (1, monthrange(2026, month)[1])])

    started = time.perf_counter()
    data = overview(client)

    assert time.perf_counter() - started < 1
    assert len(data) == 30
