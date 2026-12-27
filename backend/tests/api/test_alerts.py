"""Avisos (D111)."""

from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import Alert, BatchStatus, Role
from app.services import alerts
from app.services.imports.canonical import LineType
from app.worker import AlertChecker

pytestmark = pytest.mark.db


def at(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc)


def later(day: date) -> datetime:
    return at(day)


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    db.commit()
    return company


@pytest.fixture
def load(db, company, make_batch, make_line):
    """Carga y confirma meses enteros: `{mes: (ventas, devoluciones)}` de 2026."""
    loaded = []

    def add(months, currency="EUR", target=None):
        batch = make_batch(target or company, content=f"{len(loaded)}".encode())
        loaded.append(batch)
        row = 1
        for month, (sales, returns) in months.items():
            first, last = date(2026, month, 1), date(2026, month, monthrange(2026, month)[1])
            lines = [(first, LineType.SALE, Decimal(sales) - 1), (last, LineType.SALE, Decimal(1))]
            if returns:
                lines.append((first, LineType.RETURN, -Decimal(returns)))
            for day, kind, amount in lines:
                row += 1
                make_line(batch, row, transaction_date=at(day), line_type=kind, amount=amount,
                          currency=currency, customer_ref="CLIENTE-SECRETO")
        batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
        db.commit()
        return batch
    return add


def check(db, today=date(2026, 4, 2)):
    alerts.run_due(db, now=later(today))


def listed(client, company):
    response = client.get(f"/companies/{company.id}/alerts")
    assert response.status_code == 200, response.text
    return response.json()


def kinds(client, company):
    return [(a["kind"], a["currency"], a["period"]) for a in listed(client, company)["items"]]


@pytest.mark.parametrize("march, expected", [(800, True), (801, False)])
def test_net_sales_twenty_per_cent_below_the_month_before(client, db, company, load, march, expected):
    load({1: (1000, 0), 2: (1000, 0), 3: (march, 0)})

    check(db)

    items = listed(client, company)["items"]
    if not expected:
        assert items == []
        return
    [alert] = items
    assert (alert["kind"], alert["currency"], alert["period"]) == ("sales_drop", "EUR", "2026-03-01")
    assert (Decimal(alert["value"]), Decimal(alert["reference"]), Decimal(alert["change_pct"])) == (800, 1000, -20)


def test_each_currency_on_its_own(client, db, company, load):
    load({1: (1000, 0), 2: (1000, 0), 3: (100, 0)})
    load({1: (50, 0), 2: (50, 0), 3: (5000, 0)}, currency="GBP")

    check(db)

    assert kinds(client, company) == [("sales_drop", "EUR", "2026-03-01")]


def test_with_fewer_than_three_complete_months_there_are_no_alerts(client, db, company, load):
    load({2: (1000, 0), 3: (10, 0)})

    check(db)

    assert listed(client, company)["items"] == []


def test_a_month_that_is_not_over_is_not_compared(client, db, company, load, make_batch, make_line):
    load({1: (1000, 0), 2: (1000, 0), 3: (1000, 0)})
    batch = make_batch(company, content=b"abril")
    make_line(batch, transaction_date=at(date(2026, 4, 10)), amount=Decimal(1), currency="EUR")
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    db.commit()

    check(db, date(2026, 4, 11))

    assert listed(client, company)["items"] == []


@pytest.mark.parametrize("april, expected", [(40, True), (39, False)])
def test_returns_at_twice_the_usual(client, db, company, load, april, expected):
    # Lo habitual: la media de enero a marzo, (10 + 20 + 30) / 3 = 20.
    load({1: (1000, 10), 2: (1000, 20), 3: (1000, 30), 4: (1000, april)})

    check(db, date(2026, 5, 2))

    items = listed(client, company)["items"]
    if not expected:
        assert items == []
        return
    [alert] = items
    assert (alert["kind"], alert["period"], alert["months"]) == ("returns_up", "2026-04-01", 3)
    assert (Decimal(alert["value"]), Decimal(alert["reference"])) == (40, 20)


def test_returns_need_three_months_before_to_say_what_is_usual(client, db, company, load):
    load({1: (1000, 10), 2: (1000, 10), 3: (1000, 90)})

    check(db)

    assert listed(client, company)["items"] == []


@pytest.mark.parametrize("today, expected", [(date(2026, 4, 30), False), (date(2026, 5, 5), True)])
def test_thirty_five_days_without_data(client, db, company, load, today, expected):
    load({3: (100, 0)})                                  # La última venta, el 31 de marzo.

    check(db, today)

    items = listed(client, company)["items"]
    assert [(a["kind"], a["period"]) for a in items] == ([("no_data", "2026-03-31")] if expected else [])


def test_the_no_data_alert_is_looked_at_every_day_and_goes_when_data_arrives(client, db, company, load):
    load({3: (100, 0)})
    check(db, date(2026, 5, 4))                          # 34 días.
    assert listed(client, company)["items"] == []
    check(db, date(2026, 5, 5))
    assert len(listed(client, company)["items"]) == 1

    load({4: (100, 0)})
    check(db, date(2026, 5, 5))

    assert listed(client, company)["items"] == []


def test_the_same_situation_does_not_warn_twice(client, db, company, load):
    load({1: (1000, 0), 2: (1000, 0), 3: (100, 0)})
    check(db)
    [first] = listed(client, company)["items"]
    client.post(f"/companies/{company.id}/alerts/read", json={"ids": [first["id"]]})

    check(db, date(2026, 4, 3))
    load({3: (10, 0)})                                   # Más datos de marzo; sigue bajo.
    check(db, date(2026, 4, 3))

    data = listed(client, company)
    assert [(a["id"], a["read"]) for a in data["items"]] == [(first["id"], True)]
    assert data["unread"] == 0 and Decimal(data["items"][0]["value"]) == 110


def test_reverting_the_load_takes_its_alerts_away(client, db, company, load):
    load({1: (1000, 0), 2: (1000, 0)})
    march = load({3: (100, 0)})
    check(db)
    assert len(listed(client, company)["items"]) == 1

    march.status, march.reverted_at = BatchStatus.REVERTED, datetime.now(timezone.utc)
    db.commit()
    check(db)

    assert listed(client, company) == {"items": [], "unread": 0}
    assert db.scalar(select(Alert.retired_at)) is not None


def test_reverting_does_not_warn_about_an_older_month(client, db, company, load):
    load({1: (1000, 0), 2: (1000, 0), 3: (100, 0)})
    april = load({4: (100, 0)})
    check(db, date(2026, 5, 2))                          # Solo se mira abril: igual que marzo.
    assert listed(client, company)["items"] == []

    april.status, april.reverted_at = BatchStatus.REVERTED, datetime.now(timezone.utc)
    db.commit()
    check(db, date(2026, 5, 2))

    assert listed(client, company)["items"] == []


def test_any_member_sees_them_and_read_is_of_each_person(client, db, dev_user, make_company, make_user,
                                                         join, load):
    company = make_company("Otra")
    other = make_user("otra@example.com")
    join(other, company, Role.OWNER)
    join(dev_user, company, Role.READER)
    load({1: (1000, 0), 2: (1000, 0), 3: (100, 0)}, target=company)
    check(db)
    data = listed(client, company)
    assert data["unread"] == 1 and "CLIENTE-SECRETO" not in str(data)

    response = client.post(f"/companies/{company.id}/alerts/read",
                           json={"ids": [data["items"][0]["id"]]})

    assert response.status_code == 204, response.text
    assert listed(client, company)["unread"] == 0
    assert alerts.unread_counts(db, user_id=other.id, company_ids=[company.id]) == {company.id: 1}


def test_the_worker_looks_after_a_confirmation_and_not_before_its_time(client, db, company, load):
    checker = AlertChecker()
    checker.run_if_due(db, now=later(date(2026, 4, 2)))
    load({1: (1000, 0), 2: (1000, 0), 3: (100, 0)})

    assert checker.run_if_due(db, now=later(date(2026, 4, 2))) is None      # Acaba de mirar.
    checker.every = checker.every * 0
    assert checker.run_if_due(db, now=later(date(2026, 4, 2))) == 1
    assert checker.run_if_due(db, now=later(date(2026, 4, 2))) == 0


def test_reading_an_alert_of_another_company_does_nothing(client, db, company, make_company, make_user,
                                                          join, load):
    other = make_company("Ajena")
    owner = make_user("otra@example.com")
    join(owner, other, Role.OWNER)
    load({1: (1000, 0), 2: (1000, 0), 3: (100, 0)}, target=other)
    check(db)
    foreign = db.scalar(select(Alert.id))

    response = client.post(f"/companies/{company.id}/alerts/read", json={"ids": [str(foreign)]})

    assert response.status_code == 204
    assert alerts.unread_counts(db, user_id=owner.id, company_ids=[other.id]) == {other.id: 1}
