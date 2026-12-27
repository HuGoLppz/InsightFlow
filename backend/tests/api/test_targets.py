"""Objetivos de ventas netas por mes y moneda (mejora 5, D89). Importes calculados a mano."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db


def _at(month: int, day: int) -> datetime:
    return datetime(2026, month, day, 12, tzinfo=timezone.utc)


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    batch = make_batch(company)
    batch.status = BatchStatus.CONFIRMED
    batch.confirmed_at = datetime.now(timezone.utc)
    lines = [(_at(10, 31), "999", LineType.SALE, "EUR"),
             (_at(11, 5), "300", LineType.SALE, "EUR"),
             (_at(11, 20), "200", LineType.SALE, "EUR"),
             (_at(11, 21), "-50", LineType.RETURN, "EUR"),
             (_at(11, 8), "80", LineType.SALE, "GBP")]
    for row, (moment, amount, kind, currency) in enumerate(lines, start=2):
        make_line(batch, row=row, transaction_date=moment, amount=Decimal(amount), line_type=kind,
                  currency=currency, document_id=f"D-{row}", quantity=Decimal(1))
    db.flush()
    return company


def _put(client, company, currency="EUR", year=2026, **months):
    amounts = [months.get(f"m{m}") for m in range(1, 13)]
    return client.put(f"/companies/{company.id}/targets",
                      json={"year": year, "currency": currency, "amounts": amounts})


def _progress(client, company, **params):
    response = client.get(f"/companies/{company.id}/targets/progress", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_a_year_is_saved_and_read_back_with_the_currencies_of_the_company(client, company):
    assert _put(client, company, m10="500", m11="1000.50").status_code == 200

    year = client.get(f"/companies/{company.id}/targets", params={"year": 2026}).json()
    assert year["year"] == 2026
    assert year["currencies"] == ["EUR", "GBP"]
    assert [(t["month"], t["currency"], t["amount"]) for t in year["targets"]] == [
        (10, "EUR", "500.00"), (11, "EUR", "1000.50")]


def test_without_a_year_it_gives_the_one_of_the_last_day_with_sales(client, company):
    assert client.get(f"/companies/{company.id}/targets").json()["year"] == 2026


def test_saving_again_replaces_that_year_and_currency_only(client, company):
    _put(client, company, m10="500", m11="1000")
    _put(client, company, currency="GBP", m11="70")
    _put(client, company, year=2027, m1="10")
    _put(client, company, m11="1200")       # Sin octubre: se borra.

    year = client.get(f"/companies/{company.id}/targets", params={"year": 2026}).json()
    assert [(t["month"], t["currency"], t["amount"]) for t in year["targets"]] == [
        (11, "EUR", "1200.00"), (11, "GBP", "70.00")]


def test_the_month_in_progress_is_the_one_of_the_last_day_with_sales(client, company):
    _put(client, company, m11="1000", m12="5000")
    # Ventas netas de noviembre en euros: 300 + 200 − 50 = 450.
    progress = _progress(client, company)

    assert progress["month"] == "2026-11-01"
    assert progress["last_day"] == "2026-11-21"
    assert progress["items"] == [{"currency": "EUR", "target": "1000.00", "net_sales": "450.0000",
                                  "percent": "45.0", "remaining": "550.0000", "excess": "0"}]


def test_a_target_that_is_passed_says_by_how_much(client, company):
    _put(client, company, currency="GBP", m11="50")
    item = _progress(client, company)["items"][0]
    assert (Decimal(item["percent"]), Decimal(item["remaining"]), Decimal(item["excess"])) == (
        160, 0, 30)


def test_any_month_can_be_asked_for_and_a_month_without_target_has_nothing(client, company):
    _put(client, company, m10="1998")
    assert _progress(client, company)["items"] == []        # Noviembre, el mes en curso.
    october = _progress(client, company, month="2026-10-15")
    assert (october["month"], Decimal(october["items"][0]["percent"])) == ("2026-10-01", 50)


def test_a_currency_with_a_target_and_no_sales_has_zero(client, company):
    _put(client, company, currency="USD", m11="10")
    item = _progress(client, company)["items"][0]
    assert (Decimal(item["net_sales"]), Decimal(item["percent"]), Decimal(item["remaining"])) == (0, 0, 10)


def test_without_sales_there_is_no_month_in_progress(client, dev_user, make_company, join):
    empty = make_company("Vacía")
    join(dev_user, empty, Role.OWNER)
    assert _progress(client, empty) == {"month": None, "last_day": None, "items": []}


@pytest.mark.parametrize("body", [
    {"year": 2026, "currency": "eur", "amounts": [None] * 12},
    {"year": 2026, "currency": "EUR", "amounts": [None] * 11},
    {"year": 2026, "currency": "EUR", "amounts": ["0"] + [None] * 11},
    {"year": 2026, "currency": "EUR", "amounts": ["1.001"] + [None] * 11},
])
def test_an_amount_or_currency_that_makes_no_sense_is_rejected(client, company, body):
    assert client.put(f"/companies/{company.id}/targets", json=body).status_code == 422


@pytest.mark.parametrize(("role", "status"), [(Role.ADMIN, 200), (Role.ANALYST, 403),
                                              (Role.READER, 403)])
def test_only_owners_and_admins_set_targets_and_everybody_sees_them(
        client, db, dev_user, make_company, join, role, status):
    company = make_company()
    join(dev_user, company, role)
    assert _put(client, company, m1="10").status_code == status
    assert client.get(f"/companies/{company.id}/targets", params={"year": 2026}).status_code == 200
