"""Retención por cohortes (IMPROVEMENTS.md, mejora 8; D77). Los casos se cuentan a mano."""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)
    return company


@pytest.fixture
def sell(db, company, make_batch, make_line):
    """Una línea por cliente y día, en una carga confirmada: por defecto, ventas a mediodía."""
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def add(customers, *days, kind=LineType.SALE, hour=12, **extra):
        for customer in customers:
            for day in days:
                row = next(rows)
                make_line(batch, row=row, line_type=kind, customer_ref=customer,
                          transaction_date=datetime(day.year, day.month, day.day, hour, tzinfo=MADRID),
                          **{"amount": Decimal("10.00"), "document_id": f"F{row}", "currency": "EUR",
                             "country_code": "ES"} | extra)
    return add


@pytest.fixture
def cohorts(client, company):
    def get(**params):
        response = client.get(f"/companies/{company.id}/cohorts", params={"currency": "EUR"} | params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


def people(count, prefix="c"):
    return [f"{prefix}{n}" for n in range(count)]


def rows(body):
    """Por grupo: mes, tamaño y clientes de cada mes siguiente."""
    return [(c["month"][:7], c["customers"], [m["customers"] for m in c["months"]])
            for c in body["cohorts"]]


def shares(cohort):
    return [m["share_pct"] for m in cohort["months"]]


def test_each_group_shows_who_comes_back_each_month(sell, cohorts):
    sell(people(12), date(2025, 1, 10))
    sell(people(4), date(2025, 1, 20), date(2025, 2, 5), date(2025, 2, 6))   # Febrero, una vez.
    sell(people(3), date(2025, 4, 1))                                        # Sin pasar por marzo.
    sell(people(10, "n"), date(2025, 2, 1))
    sell(["n0"], date(2025, 4, 30))

    body = cohorts()

    assert rows(body) == [("2025-01", 12, [4, 0, 3]), ("2025-02", 10, [0, 1]),
                          ("2025-03", 0, [0]), ("2025-04", 0, [])]
    assert shares(body["cohorts"][0]) == ["33.3", "0.0", "25.0"]
    assert shares(body["cohorts"][1]) == ["0.0", "10.0"]
    assert (body["last_day"], body["history_from"]) == ("2025-04-30", "2025-01-10")
    assert set(body["definitions"]) == {"cohort", "retention", "small", "history"}


def test_a_small_group_has_no_percentages(sell, cohorts):
    sell(people(9), date(2025, 1, 10), date(2025, 2, 10))
    (january, _) = cohorts()["cohorts"]
    assert (january["customers"], january["months"][0]["customers"], shares(january)) == (9, 9, [None])


@pytest.mark.parametrize("last, complete", [(date(2025, 3, 30), False), (date(2025, 3, 31), True)])
def test_the_month_without_all_its_days_is_marked(sell, cohorts, last, complete):
    sell(people(1), date(2025, 1, 10), date(2025, 2, 10))
    sell([None], last)                          # Hasta aquí hay datos, aunque no sea de un cliente.

    groups = cohorts()["cohorts"]

    assert [m["complete"] for m in groups[0]["months"]] == [True, complete]
    assert [g["complete"] for g in groups] == [True, True, complete]


def test_groups_near_the_start_of_the_history_are_marked(sell, cohorts):
    sell([None], date(2025, 1, 1))              # Hay historia desde el 1 de enero.
    sell(people(1), date(2025, 3, 31))          # El 1 de marzo, 59 días; el 1 de abril, 90.
    sell(people(1, "n"), date(2025, 4, 1))
    assert [c["short_history"] for c in cohorts()["cohorts"]] == [True, False]


def test_only_sales_count_and_days_are_those_of_the_company(sell, cohorts):
    sell(["ana"], date(2025, 1, 5), kind=LineType.RETURN)
    sell(["ana"], date(2025, 2, 1), hour=0)     # En UTC, aún enero.
    sell(["ana"], date(2025, 3, 5), kind=LineType.CANCELLATION)
    sell([None], date(2025, 3, 5))
    assert rows(cohorts()) == [("2025-02", 1, [0]), ("2025-03", 0, [])]


def test_the_sizes_are_the_new_customers_of_each_month(sell, cohorts, client, company):
    sell(people(5), date(2025, 1, 31), date(2025, 2, 1), date(2025, 4, 2))
    sell(people(3, "n"), date(2025, 2, 28), date(2025, 3, 1))
    sell(people(2, "z"), date(2025, 4, 1))

    evolution = client.get(f"/companies/{company.id}/new-customers/evolution", params={
        "currency": "EUR", "date_from": "2025-01-01", "date_to": "2025-04-02",
        "granularity": "month"}).json()["points"]

    groups = cohorts()["cohorts"]
    assert [(c["month"], c["customers"]) for c in groups] == [
        (p["period_start"], p["new_customers"]) for p in evolution]
    assert [c["customers"] for c in groups] == [5, 3, 0, 2]


def test_it_shows_24_groups_and_12_months_of_each(sell, cohorts):
    sell(["old"], date(2022, 12, 1), date(2024, 6, 1))
    sell(["ana"], date(2023, 1, 1), date(2024, 1, 1), date(2024, 2, 1))
    sell(["end"], date(2024, 12, 31))

    groups = cohorts()["cohorts"]

    assert (len(groups), groups[0]["month"], groups[-1]["month"]) == (24, "2023-01-01", "2024-12-01")
    # Doce meses después aún se ve; trece, no.
    assert [m["customers"] for m in groups[0]["months"]] == [0] * 11 + [1]
    assert "old" not in str(groups) and groups[-1]["customers"] == 1


def test_each_place_and_currency_has_its_own_groups(sell, cohorts):
    sell(["ana"], date(2025, 1, 5))
    sell(["ana"], date(2025, 2, 5), country_code="FR")
    sell(["ana"], date(2025, 2, 6), currency="USD")

    assert rows(cohorts()) == [("2025-01", 1, [1]), ("2025-02", 0, [])]
    france = cohorts(country="FR")
    assert rows(france) == [("2025-02", 1, [])]
    assert france["history_from"] == "2025-01-05"       # La historia es la de toda la empresa (D67).
    assert rows(cohorts(currency="USD")) == [("2025-02", 1, [])]


def test_without_identified_customers_there_are_no_groups(sell, cohorts):
    sell([None], date(2025, 1, 5))
    body = cohorts()
    assert (body["last_day"], body["cohorts"]) == ("2025-01-05", [])


def test_a_company_without_sales_has_no_groups(cohorts):
    body = cohorts()
    assert (body["last_day"], body["history_from"], body["cohorts"]) == (None, None, [])
