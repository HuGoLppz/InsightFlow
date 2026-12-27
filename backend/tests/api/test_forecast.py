"""La estimación de los próximos meses (D112)."""

from calendar import monthrange
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role

pytestmark = pytest.mark.db


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    db.commit()
    return company


@pytest.fixture
def load(db, company, make_batch, make_line):
    """Un mes entero por valor, desde enero de `year`: la venta del día 1 y 1 el último día."""
    loaded = []

    def add(values, currency="EUR", year=2024, country=None, confirm=True):
        batch = make_batch(company, content=f"{len(loaded)}".encode())
        loaded.append(batch)
        row = 1
        for index, value in enumerate(values):
            y, month = year + index // 12, index % 12 + 1
            for day, amount in ((1, Decimal(value) - 1), (monthrange(y, month)[1], Decimal(1))):
                row += 1
                make_line(batch, row, amount=amount, currency=currency, country_code=country,
                          transaction_date=datetime(y, month, day, 12, tzinfo=timezone.utc))
        if confirm:
            batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
        db.commit()
    return add


def ask(client, company, **params):
    response = client.get(f"/companies/{company.id}/indicators/forecast", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_the_next_three_months_of_each_currency(client, company, load):
    load([100] * 12 + [110] * 12)
    load([200] * 24, currency="GBP")

    body = ask(client, company)

    assert [c["currency"] for c in body["by_currency"]] == ["EUR", "GBP"]
    euros, pounds = body["by_currency"]
    assert euros["last_month"] == "2025-12-01" and euros["missing_months"] == 0
    assert [(m["month"], m["estimate"], m["low"], m["high"]) for m in euros["months"]] == [
        (f"2026-0{n}-01", "121.00", "108.90", "133.10") for n in (1, 2, 3)]
    assert Decimal(euros["growth_pct"]) == 10
    assert [p["net_sales"] for p in euros["history"]][-1] == "110.0000"
    assert len(euros["history"]) == 12
    assert [m["estimate"] for m in pounds["months"]] == ["200.00"] * 3
    assert "estimación" in body["definitions"]["estimate"].lower()


def test_with_less_than_24_complete_months_it_says_how_many_are_missing(client, company, load):
    load([100] * 20)

    [euros] = ask(client, company)["by_currency"]

    assert (euros["complete_months"], euros["missing_months"], euros["months"]) == (20, 4, [])


def test_a_month_that_is_not_finished_does_not_count(db, client, company, load, make_batch,
                                                    make_line):
    load([100] * 24)
    batch = make_batch(company, content=b"suelto")
    make_line(batch, 2, amount=Decimal(999999), currency="EUR",
              transaction_date=datetime(2026, 1, 10, 12, tzinfo=timezone.utc))
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    db.commit()

    [euros] = ask(client, company)["by_currency"]

    assert euros["last_month"] == "2025-12-01"
    assert [m["estimate"] for m in euros["months"]] == ["100.00"] * 3


def test_loads_not_confirmed_do_not_count(client, company, load):
    load([100] * 24, confirm=False)

    assert ask(client, company)["by_currency"] == []


def test_filtered_by_country(client, company, load):
    load([100] * 24, country="ES")
    load([50] * 24, country="FR")

    [all_places] = ask(client, company)["by_currency"]
    [france] = ask(client, company, country="FR")["by_currency"]

    assert all_places["months"][0]["estimate"] == "150.00"
    assert france["months"][0]["estimate"] == "50.00"
