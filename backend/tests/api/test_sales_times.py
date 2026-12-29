"""Días y horas de venta (IMPROVEMENTS.md, mejora 18; D81). Los casos se cuentan a mano."""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
MONDAY = date(2025, 3, 3)


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)
    return company


@pytest.fixture
def sell(db, company, make_batch, make_line):
    """Una venta de 10 EUR en una carga confirmada; `at=None`: el archivo no traía la hora."""
    batches, rows = {}, itertools.count(2)

    def add(day, at="12:00", *, batch="a", kind=LineType.SALE, **extra):
        if batch not in batches:
            made = make_batch(company, content=batch.encode())
            made.status, made.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
            made.profile_snapshot = {"name": "Perfil", "timezone": "Europe/Madrid"}
            batches[batch] = made
        hour, minute = map(int, (at or "0:00").split(":"))
        row = next(rows)
        make_line(batches[batch], row=row, line_type=kind,
                  transaction_date=datetime(day.year, day.month, day.day, hour, minute, tzinfo=MADRID),
                  **{"amount": Decimal("10.00"), "document_id": f"F{row}", "currency": "EUR",
                     "country_code": "ES"} | extra)
    return add


@pytest.fixture
def times(client, company):
    def get(date_from="2025-03-03", date_to="2025-03-16", **params):
        response = client.get(f"/companies/{company.id}/sales-times",
                              params={"date_from": date_from, "date_to": date_to} | params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


def block(body, currency="EUR"):
    return next(b for b in body["by_currency"] if b["currency"] == currency)


def cell(b, weekday, hour):
    return next(c for c in b["cells"] if (c["weekday"], c["hour"]) == (weekday, hour))


def figures(entry):
    return (entry["net_sales"], entry["orders"], entry["avg_net_sales"], entry["avg_orders"])


@pytest.fixture
def two_weeks(sell):
    """Del 3 al 16 de marzo de 2025: dos lunes, dos martes…"""
    sell(MONDAY, "10:15", amount=Decimal("30.00"), document_id="A")
    sell(MONDAY, "11:00", amount=Decimal("6.00"), document_id="A")        # El mismo pedido.
    sell(MONDAY, "10:30", amount=Decimal("-4.00"), kind=LineType.RETURN)  # Resta, sin ser pedido.
    sell(date(2025, 3, 4), "13:00", amount=Decimal("8.00"), document_id="B")
    sell(date(2025, 3, 16), "10:00", amount=Decimal("5.00"), document_id="C")


def test_by_weekday_and_hour_with_the_average_of_the_calendar_days(two_weeks, times):
    b = block(times())

    assert (b["net_sales"], b["orders"], b["has_hours"], b["timed_share_pct"]) == (
        "45.0000", 3, True, "100.0")
    assert [d["weekday"] for d in b["days"]] == list(range(7))
    assert {d["days"] for d in b["days"]} == {2}
    # Lunes: 30 + 6 − 4 = 32 en un pedido; entre dos lunes, aunque el segundo no vendió.
    assert figures(b["days"][0]) == ("32.0000", 1, "16.00", "0.50")
    assert figures(b["days"][2]) == ("0", 0, "0.00", "0.00")
    assert b["hours"] == [10, 11, 12, 13]                      # Sin las horas vacías de los extremos.
    assert len(b["cells"]) == 7 * 4
    # El pedido A cuenta una vez, a la hora de su primera línea.
    assert figures(cell(b, 0, 10)) == ("26.0000", 1, "13.00", "0.50")
    assert figures(cell(b, 0, 11)) == ("6.0000", 0, "3.00", "0.00")
    assert figures(cell(b, 6, 10)) == ("5.0000", 1, "2.50", "0.50")


def test_the_best_and_the_worst_slots(two_weeks, times):
    highlights = block(times())["highlights"]

    best = [(s["weekday"], s["hour"], s["value"]) for s in highlights["net_sales"]["best"]]
    assert best == [(0, 10, "13.00"), (1, 13, "4.00")]
    # Cuatro franjas con actividad: dos arriba y dos abajo como mucho no se repiten.
    worst = [(s["weekday"], s["hour"]) for s in highlights["net_sales"]["worst"]]
    assert worst == [(6, 10), (0, 11)]
    assert highlights["orders"]["best"][0]["value"] == "0.50"


def test_the_quietest_slots_are_within_the_usual_opening_hours(sell, times):
    """D134: una venta suelta a las 7 no convierte las 7 en la hora más floja."""
    for week, day in enumerate((date(2025, 3, 3), date(2025, 3, 10), date(2025, 3, 17))):
        sell(day, "10:00", amount=Decimal("90.00"))
        sell(day, "11:00", amount=Decimal("80.00"))
        sell(day, "13:00", amount=Decimal("70.00"))
        if week == 0:
            sell(day, "7:00", amount=Decimal("1.00"))
            sell(day, "12:00", amount=Decimal("6.00"))    # Entre dos horas habituales: abierto.
    sell(date(2025, 3, 4), "9:00", amount=Decimal("1.00"))     # Un martes de tres: no se sabe si abre.
    sell(date(2025, 3, 23), "9:00", amount=Decimal("1.00"))    # Los datos llegan al último domingo.

    ranking = block(times(date_to="2025-03-23"))["highlights"]["net_sales"]

    assert [(s["weekday"], s["hour"]) for s in ranking["worst"]] == [(0, 12)]
    assert [(s["weekday"], s["hour"]) for s in ranking["best"]] == [(0, 10), (0, 11), (0, 13)]


def test_only_the_days_with_data_count_for_the_average(two_weeks, times):
    # El periodo va más allá de los datos: del 3 al 16 hay ventas, lo demás no se sabe.
    b = block(times("2025-02-01", "2025-04-30"))
    assert b["days"][0]["days"] == 2


def test_without_the_time_only_the_weekdays(sell, times):
    sell(MONDAY, None)
    sell(date(2025, 3, 5), None, amount=Decimal("20.00"))

    b = block(times())

    assert (b["has_hours"], b["timed_share_pct"], b["hours"], b["cells"]) == (False, "0.0", [], [])
    assert b["days"][2]["net_sales"] == "20.0000"
    assert b["highlights"]["net_sales"]["best"][0] == {"weekday": 2, "hour": None, "value": "20.00"}


def test_with_both_the_hours_only_use_the_sales_that_have_one(sell, times):
    sell(MONDAY, "9:00", amount=Decimal("30.00"))
    sell(MONDAY, None, batch="sin hora", amount=Decimal("10.00"))

    b = block(times())

    assert (b["has_hours"], b["timed_share_pct"]) == (True, "75.0")
    assert (b["days"][0]["net_sales"], b["days"][0]["orders"]) == ("40.0000", 2)
    assert b["hours"] == [9]
    assert figures(cell(b, 0, 9)) == ("30.0000", 1, "30.00", "1.00")


def test_midnight_is_judged_in_the_zone_of_the_file(db, company, sell, times):
    # La empresa en Canarias y el archivo en Madrid: la medianoche de Madrid sigue sin ser hora.
    company.timezone = "Atlantic/Canary"
    sell(date(2025, 3, 4), None)
    assert block(times())["has_hours"] is False


def test_the_clock_changes_do_not_lose_sales(sell, times):
    sell(date(2025, 3, 30), "1:30")
    sell(date(2025, 3, 30), "3:30")        # Las 2 no existieron ese domingo.
    b = block(times("2025-03-24", "2025-04-06"))
    assert b["net_sales"] == "20.0000"
    assert sum(Decimal(c["net_sales"]) for c in b["cells"]) == Decimal("20")


def test_orders_are_unavailable_if_a_sale_has_no_document(sell, times):
    sell(MONDAY, "10:00", document_id=None)
    b = block(times())
    assert (b["orders"], b["days"][0]["orders"], b["days"][0]["avg_orders"]) == (None, None, None)
    assert b["cells"][0]["orders"] is None
    assert b["highlights"]["orders"] is None


def test_each_currency_apart_and_only_the_chosen_place(sell, times):
    sell(MONDAY, "10:00")
    sell(MONDAY, "11:00", currency="GBP", country_code="GB")

    assert [b["currency"] for b in times()["by_currency"]] == ["EUR", "GBP"]
    assert [b["currency"] for b in times(country="GB")["by_currency"]] == ["GBP"]
    assert block(times(country="GB"), "GBP")["hours"] == [11]


def test_the_place_filter_gives_the_same_figures(two_weeks, times):
    everywhere, filtered = block(times()), block(times(country="ES"))
    assert filtered == everywhere


def test_a_period_backwards_is_rejected(client, company):
    response = client.get(f"/companies/{company.id}/sales-times",
                          params={"date_from": "2025-03-02", "date_to": "2025-03-01"})
    assert response.status_code == 422
