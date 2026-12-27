"""De la primera a la segunda compra (IMPROVEMENTS.md, mejora 38; D100). Contado a mano."""

from datetime import date, timedelta

import pytest

from app.services.imports.canonical import LineType
from tests.api.test_cohorts import company, people, sell  # noqa: F401  (fixtures)

pytestmark = pytest.mark.db

START = date(2025, 1, 10)


def day(n):
    return START + timedelta(days=n)


@pytest.fixture
def second(client, company):  # noqa: F811
    def get(**params):
        query = {"currency": "EUR", "date_from": "2025-01-01", "date_to": "2025-01-31"} | params
        response = client.get(f"/companies/{company.id}/cohorts/second-purchase", params=query)
        assert response.status_code == 200, response.text
        return response.json()
    return get


def horizons(body):
    return [(h["days"], h["customers"], h["returned"], h["share_pct"]) for h in body["horizons"]]


def test_each_horizon_counts_only_those_who_have_had_that_time(sell, second):  # noqa: F811
    sell(people(20), START)
    sell(people(4), day(30))                              # 4 vuelven a los 30 días justos.
    sell(people(2, "x"), START)
    sell(["x0", "x1"], START)                             # El mismo día no es la segunda.
    sell(people(6)[4:], day(31), day(40))                 # c4 y c5: a los 31.
    sell(["c6"], day(200))
    sell(["otro"], day(100))                              # Fuera del periodo (febrero…).
    sell(["ultimo"], day(200))                            # Datos hasta el día 200.

    body = second()

    assert body["customers"] == 22                        # 20 «c» y 2 «x».
    # 30: 4 de 22. 60 y 90: 6 de 22. 365: nadie ha tenido un año.
    assert horizons(body) == [(30, 22, 4, "18.2"), (60, 22, 6, "27.3"), (90, 22, 6, "27.3"),
                              (365, 0, 0, None)]
    assert body["returned"] == 7
    assert body["short_history"] is True and body["history_from"] == "2025-01-10"
    assert body["distribution"] == []                     # Menos de 10 han vuelto.
    assert body["median_days"] is None


def test_the_second_purchase_is_the_first_on_another_local_day(sell, second):  # noqa: F811
    sell(people(10), START, hour=23)
    sell(people(10), day(1), hour=0)                      # Una hora después, otro día.
    body = second()
    assert horizons(body)[0][:1] == (30,)
    assert body["returned"] == 10
    assert body["median_days"] == "1"


def test_fewer_than_ten_has_no_percentage(sell, second):  # noqa: F811
    sell(people(9), START)
    sell(["otro"], day(400))
    assert [h["share_pct"] for h in second()["horizons"]] == [None] * 4
    assert [h["customers"] for h in second()["horizons"]] == [9] * 4


def test_only_first_purchases_of_the_period_enter(sell, second):  # noqa: F811
    sell(people(10), date(2024, 12, 31))
    sell(people(10), date(2025, 1, 5))                    # Ya habían comprado.
    sell(people(10, "n"), date(2025, 1, 31))
    sell(people(10, "f"), date(2025, 2, 1))
    sell(people(2, "r"), START, kind=LineType.RETURN)     # Una devolución no es compra.
    assert second()["customers"] == 10


def test_median_and_distribution(sell, second):  # noqa: F811
    for i, gap in enumerate([1, 30, 31, 60, 61, 90, 91, 180, 181, 365, 366]):
        sell([f"c{i}"], START)
        sell([f"c{i}"], day(gap))
    sell(["otro"], day(400))

    body = second()

    assert body["median_days"] == "90"
    assert [(b["from_days"], b["to_days"], b["customers"]) for b in body["distribution"]] == [
        (1, 30, 2), (31, 60, 2), (61, 90, 2), (91, 180, 2), (181, 365, 2), (366, None, 1)]
    assert body["distribution"][0]["share_pct"] == "18.2"


def test_products_of_the_first_and_the_second_purchase(sell, second):  # noqa: F811
    sell(people(10), START, product_ref="A", product_name="Taza")
    sell(people(10, "b"), START, product_ref="B", product_name="Plato")
    sell(people(9, "z"), START, product_ref="Z", product_name="Poco")
    sell(people(6), day(20), product_ref="S", product_name="Vela")   # 6 de «A» vuelven.
    sell(people(2), day(20), product_ref="T", product_name="Jarra")
    sell(people(4, "b"), day(95), product_ref="S", product_name="Vela")
    sell(["otro"], day(100))

    body = second()

    # A 90 días: 6 de 29. Por producto: A 6 de 10, B 0 de 10; Z no llega a 10.
    assert body["average_pct"] == "20.7"
    assert [(p["product_name"], p["customers"], p["returned"], p["share_pct"])
            for p in body["first_products"]] == [("Taza", 10, 6, "60.0"), ("Plato", 10, 0, "0.0")]
    # Los 10 que vuelven: 10 compran Vela y 2 Jarra.
    assert body["returned"] == 10
    assert [(p["product_name"], p["customers"], p["share_pct"])
            for p in body["second_products"]] == [("Vela", 10, "100.0"), ("Jarra", 2, "20.0")]
    assert set(body["definitions"]) >= {"first", "second", "horizons", "products", "cause"}


def test_without_sales_or_with_another_currency(sell, second):  # noqa: F811
    body = second()
    assert (body["customers"], body["last_day"], body["first_products"]) == (0, None, [])
    sell(people(10), START)
    assert second(currency="GBP")["customers"] == 0
    assert second(country="FR")["customers"] == 0


def test_an_upside_down_period_is_refused(client, company):  # noqa: F811
    response = client.get(f"/companies/{company.id}/cohorts/second-purchase",
                          params={"currency": "EUR", "date_from": "2025-02-01",
                                  "date_to": "2025-01-01"})
    assert response.status_code == 422
