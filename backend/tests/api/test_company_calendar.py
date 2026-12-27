"""Semana y año de la empresa (D114)."""

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import ActivityLog, BatchStatus, ReportFrequency, Role, SalesTarget
from app.services import report_mail

pytestmark = pytest.mark.db

# 7 de marzo de 2026 es sábado y el 8, domingo.
SATURDAY, SUNDAY = (datetime(2026, 3, day, 12, tzinfo=timezone.utc) for day in (7, 8))
PERIOD = {"date_from": "2026-03-01", "date_to": "2026-03-14"}


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    db.commit()
    return company


@pytest.fixture
def sales(db, company, make_batch, make_line):
    batch = make_batch(company)
    make_line(batch, 2, transaction_date=SATURDAY, amount=Decimal("100"), currency="EUR",
              product_ref="P1", customer_ref="C1")
    make_line(batch, 3, transaction_date=SUNDAY, amount=Decimal("50"), currency="EUR",
              product_ref="P1", customer_ref="C2")
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    db.commit()
    return batch


def get(client, company, path, **params):
    response = client.get(f"/companies/{company.id}/{path}", params={**PERIOD, **params})
    assert response.status_code == 200, response.text
    return response.json()


def change(client, company, **values):
    return client.patch(f"/companies/{company.id}", json=values)


def test_the_week_starts_on_monday_and_the_year_in_january_until_changed(client, company):
    data = client.get(f"/companies/{company.id}").json()
    assert (data["week_start"], data["year_start_month"]) == (0, 1)


@pytest.mark.parametrize("role", [Role.OWNER, Role.ADMIN])
def test_owners_and_admins_change_them_and_it_is_noted(client, db, dev_user, make_company, join, role):
    company = make_company()
    join(dev_user, company, role)
    db.commit()

    response = change(client, company, week_start=6, year_start_month=4)

    assert response.status_code == 200, response.text
    assert (response.json()["week_start"], response.json()["year_start_month"]) == (6, 4)
    entry = db.scalar(select(ActivityLog).where(ActivityLog.company_id == company.id))
    assert (entry.action, entry.detail) == ("company.updated", "week_start,year_start_month")


@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_others_cannot_change_them(client, db, dev_user, make_company, join, role):
    company = make_company()
    join(dev_user, company, role)
    db.commit()

    assert change(client, company, week_start=6).status_code == 403
    assert change(client, company, year_start_month=4).status_code == 403


@pytest.mark.parametrize("values", [{"week_start": 7}, {"week_start": -1},
                                    {"year_start_month": 0}, {"year_start_month": 13}])
def test_days_and_months_that_do_not_exist_are_rejected(client, company, values):
    assert change(client, company, **values).status_code == 422


def weeks(points, key="net_sales"):
    return [(p["period_start"], Decimal(p[key])) for p in points]


def test_the_charts_by_week_start_on_the_chosen_day(client, company, sales):
    def all_charts():
        evolution = get(client, company, "indicators/evolution", granularity="week")
        returns = get(client, company, "returns/evolution", granularity="week", currency="EUR")
        products = get(client, company, "products/evolution", granularity="week", currency="EUR",
                       product_ref="P1")
        return (weeks(evolution["series"][0]["points"]), weeks(returns["points"], "sales"),
                weeks(products["points"]))

    monday = [("2026-02-23", Decimal(0)), ("2026-03-02", Decimal(150)), ("2026-03-09", Decimal(0))]
    assert all_charts() == (monday,) * 3

    assert change(client, company, week_start=6).status_code == 200

    # La semana del domingo 1 al sábado 7 y la del domingo 8 al sábado 14. Lo guardado no vale.
    sunday = [("2026-03-01", Decimal(100)), ("2026-03-08", Decimal(50))]
    assert all_charts() == (sunday,) * 3


def test_new_and_returning_customers_by_week_follow_it_too(client, company, sales):
    change(client, company, week_start=6)

    points = get(client, company, "new-customers/evolution", granularity="week", currency="EUR")["points"]

    assert [p["period_start"] for p in points] == ["2026-03-01", "2026-03-08"]


@pytest.mark.parametrize("week_start, today, expected", [
    (0, date(2026, 3, 11), (date(2026, 3, 2), date(2026, 3, 8))),
    (6, date(2026, 3, 11), (date(2026, 3, 1), date(2026, 3, 7))),
    (6, date(2026, 3, 8), (date(2026, 3, 1), date(2026, 3, 7))),     # El domingo ya es otra.
    (6, date(2026, 3, 7), (date(2026, 2, 22), date(2026, 2, 28))),
])
def test_the_weekly_report_covers_the_companys_last_week(week_start, today, expected):
    assert report_mail.last_period(ReportFrequency.WEEKLY, today, week_start) == expected


def test_targets_by_year_follow_the_companys_year(client, db, company, sales):
    change(client, company, year_start_month=4)
    url = f"/companies/{company.id}/targets"

    # Las ventas acaban en marzo de 2026: es el año 2025-26, de abril de 2025 a marzo de 2026.
    assert client.get(url).json()["year"] == 2025
    amounts = [str(100 * n) for n in range(1, 13)]
    response = client.put(url, json={"year": 2025, "currency": "EUR", "amounts": amounts})
    assert response.status_code == 200, response.text

    stored = {row.month: row.amount for row in db.scalars(
        select(SalesTarget).where(SalesTarget.company_id == company.id))}
    assert stored[date(2025, 4, 1)] == 100 and stored[date(2026, 3, 1)] == 1200
    assert len(stored) == 12 and min(stored) == date(2025, 4, 1)
    listed = client.get(url, params={"year": 2025}).json()["targets"]
    assert [(t["month"], Decimal(t["amount"])) for t in listed][:2] == [(4, 100), (5, 200)]
    assert listed[-1]["month"] == 3
    entry = db.scalar(select(ActivityLog).where(ActivityLog.action == "company.targets_updated"))
    assert entry.detail == "2025-26 EUR"
