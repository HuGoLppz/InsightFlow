"""Gasto de un cliente a 3, 6 y 12 meses (IMPROVEMENTS.md, mejora 30; D85), contado a mano."""

from datetime import date
from decimal import Decimal

import pytest

from app.services.imports.canonical import LineType
from tests.api.test_cohorts import company, people, sell  # noqa: F401  (fixtures)

pytestmark = pytest.mark.db


@pytest.fixture
def spend(client, company):  # noqa: F811
    def get(**params):
        response = client.get(f"/companies/{company.id}/cohorts/spend",
                              params={"currency": "EUR"} | params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


def group(body, month):
    return next(c for c in body["cohorts"] if c["month"].startswith(month))


def averages(cohort):
    return [s["average"] for s in cohort["spend"]]


def test_the_first_three_months_include_that_of_the_first_purchase(sell, spend):  # noqa: F811
    sell(people(10), date(2025, 1, 31))                      # 10 € cada uno.
    sell(people(5), date(2025, 3, 31))                       # Tercer mes: dentro.
    sell(people(5), date(2025, 4, 1))                        # Cuarto: fuera de «3 meses».
    sell(people(2), date(2025, 2, 1), kind=LineType.RETURN, amount=Decimal("-10.00"))
    sell(["c0"], date(2025, 2, 2), kind=LineType.SHIPPING)   # No son ventas (D1).
    sell(["otro"], date(2025, 6, 30))                        # Hasta aquí hay datos.

    body = spend()

    january = group(body, "2025-01")
    assert (january["customers"], january["short_history"]) == (10, True)
    # 3 meses: 100 + 50 − 20 = 130 → 13. 6 meses: 180 → 18. 12 meses: aún no se sabe.
    assert averages(january) == ["13.00", "18.00", None]
    assert [s["reason"] for s in january["spend"]] == [None, None, "incomplete"]
    assert [(t["months"], t["average"], t["customers"], t["cohorts"]) for t in body["summary"]] == [
        (3, "13.00", 10, 1), (6, "18.00", 10, 1), (12, None, 0, 0)]
    assert set(body["definitions"]) == {"window", "who", "complete", "history"}


@pytest.mark.parametrize("last, value", [(date(2025, 3, 30), None), (date(2025, 3, 31), "10.00")])
def test_the_months_must_be_complete(sell, spend, last, value):  # noqa: F811
    sell(people(10), date(2025, 1, 10))
    sell(["otro"], last)
    assert group(spend(), "2025-01")["spend"][0]["average"] == value


def test_small_groups_are_left_out(sell, spend):  # noqa: F811
    sell(people(9), date(2025, 1, 10))
    sell(["otro"], date(2025, 12, 31))
    body = spend()
    assert [s["reason"] for s in group(body, "2025-01")["spend"]] == ["small"] * 3
    assert body["summary"][0]["average"] is None


def test_the_summary_weighs_each_group_by_its_customers(sell, spend):  # noqa: F811
    sell(people(10), date(2025, 1, 10))                                   # 10 × 10 €.
    sell(people(30, "n"), date(2025, 2, 10), amount=Decimal("30.00"))     # 30 × 30 €.
    sell(["otro"], date(2025, 4, 30))
    three = spend()["summary"][0]
    # (100 + 900) / 40 = 25, no la media de 10 y 30.
    assert (three["average"], three["customers"], three["cohorts"], three["short_history"]) == (
        "25.00", 40, 2, True)


def test_the_place_filter_and_no_sales(sell, spend):  # noqa: F811
    sell(people(10), date(2025, 1, 10))
    body = spend(country="FR")
    assert (body["cohorts"], [s["average"] for s in body["summary"]]) == ([], [None] * 3)
