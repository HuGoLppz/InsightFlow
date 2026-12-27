"""Endpoints de indicadores (tarea 3.6). El cálculo se prueba en tests/db/test_indicators.py."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)       # Basta con poder consultar.
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, (day, amount, doc) in enumerate([(2, "100.00", "F-1"), (3, "50.00", "F-2"),
                                               (16, "-30.00", "F-1")], start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, day, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), document_id=doc, quantity=Decimal(1), currency="EUR",
                  line_type=LineType.SALE if amount[0] != "-" else LineType.RETURN)
    return company


def test_the_summary_gives_each_indicator_with_its_definition(client, company):
    response = client.get(f"/companies/{company.id}/indicators",
                          params={"date_from": "2026-03-01", "date_to": "2026-03-31"})

    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "Europe/Madrid"
    (eur,) = body["current"]["by_currency"]
    assert eur["currency"] == "EUR"
    assert Decimal(eur["net_sales"]["value"]) == Decimal("120.00")
    assert eur["orders"] == {"value": 2, "available": True, "reason": None}
    assert Decimal(eur["average_order_value"]["value"]) == Decimal("60.00")
    assert body["previous"] is None
    assert body["comparison_unavailable_reason"]
    assert set(body["definitions"]) >= {"net_sales", "orders", "units", "average_order_value"}


def test_the_evolution_has_one_point_per_week(client, company):
    response = client.get(f"/companies/{company.id}/indicators/evolution",
                          params={"date_from": "2026-03-02", "date_to": "2026-03-22",
                                  "granularity": "week"})

    assert response.status_code == 200
    (eur,) = response.json()["series"]
    assert [(p["period_start"], Decimal(p["net_sales"])) for p in eur["points"]] == [
        ("2026-03-02", Decimal("150.00")), ("2026-03-09", Decimal("0")), ("2026-03-16", Decimal("-30.00"))]
    assert "lunes" in response.json()["definition"]


def test_a_period_that_ends_before_it_starts_is_rejected(client, company):
    response = client.get(f"/companies/{company.id}/indicators",
                          params={"date_from": "2026-03-31", "date_to": "2026-03-01"})
    assert response.status_code == 422
    assert "anterior" in response.json()["detail"]


def test_too_many_points_are_rejected(client, company):
    response = client.get(f"/companies/{company.id}/indicators/evolution",
                          params={"date_from": "2020-01-01", "date_to": "2026-12-31",
                                  "granularity": "day"})
    assert response.status_code == 422
    assert "semana" in response.json()["detail"]


def test_the_indicators_of_another_company_are_not_found(client, dev_user, make_company):
    response = client.get(f"/companies/{make_company('Ajena').id}/indicators",
                          params={"date_from": "2026-03-01", "date_to": "2026-03-31"})
    assert response.status_code == 404


def test_the_days_with_sales_say_where_the_panel_can_start(client, company):
    response = client.get(f"/companies/{company.id}/indicators/coverage")

    assert response.status_code == 200
    assert response.json() == {"timezone": "Europe/Madrid", "first_day": "2026-03-02",
                               "last_day": "2026-03-16"}


def test_the_summary_gives_the_change_against_the_previous_period(client, company):
    # Del 10 al 16 de marzo frente al 3 al 9 (los datos empiezan el 2: hay comparación).
    # Antes: 50 netos, 1 pedido, 1 unidad. Ahora: la devolución de -30 y 0 pedidos; el
    # fixture le da cantidad 1, así que las unidades son 1 en los dos periodos.
    response = client.get(f"/companies/{company.id}/indicators",
                          params={"date_from": "2026-03-10", "date_to": "2026-03-16"})

    assert response.status_code == 200
    (eur,) = response.json()["changes"]
    assert eur["currency"] == "EUR"
    assert Decimal(eur["net_sales"]["value"]) == Decimal("-160")      # (-30 - 50) / 50
    assert Decimal(eur["orders"]["value"]) == Decimal("-100")
    assert Decimal(eur["units"]["value"]) == Decimal("0")
    assert eur["average_order_value"]["available"] is False           # Ahora no hay pedidos.
    assert eur["average_order_value"]["reason"]


def test_the_summary_can_be_compared_with_the_year_before(client, company):
    # Del 3/03/2027 al 9/03/2027 frente a las mismas fechas de 2026: 50 netos.
    params = {"date_from": "2027-03-03", "date_to": "2027-03-09"}
    url = f"/companies/{company.id}/indicators"

    by_default = client.get(url, params=params).json()
    a_year = client.get(url, params=params | {"compare": "year"}).json()

    assert by_default["previous"]["date_from"] == "2027-02-24"
    assert (a_year["previous"]["date_from"], a_year["previous"]["date_to"]) == (
        "2026-03-03", "2026-03-09")
    (eur,) = a_year["previous"]["by_currency"]
    assert Decimal(eur["net_sales"]["value"]) == Decimal("50.00")


def test_an_unknown_comparison_is_explained(client, company):
    response = client.get(f"/companies/{company.id}/indicators", params={
        "date_from": "2026-03-01", "date_to": "2026-03-31", "compare": "month"})
    assert response.status_code == 422
    assert "Comparación" in response.text


def test_the_first_year_of_the_calendar_has_no_year_before(client, company, db):
    company.timezone = "UTC"
    db.flush()
    response = client.get(f"/companies/{company.id}/indicators", params={
        "date_from": "0002-03-01", "date_to": "0002-03-31", "compare": "year"})
    assert response.status_code == 200, response.text
    assert response.json()["previous"] is None
    assert "antiguo" in response.json()["comparison_unavailable_reason"]


def test_without_comparison_there_are_no_changes(client, company):
    response = client.get(f"/companies/{company.id}/indicators",
                          params={"date_from": "2026-03-01", "date_to": "2026-03-31"})

    assert response.json()["changes"] is None


# --- Otras fechas (D86) -----------------------------------------------------------------

def _custom(client, company, date_from, date_to, compare_from, compare_to):
    return client.get(f"/companies/{company.id}/indicators", params={
        "date_from": date_from, "date_to": date_to, "compare": "custom",
        "compare_from": compare_from, "compare_to": compare_to})


def test_the_summary_can_be_compared_with_any_dates(client, company):
    # Del 10 al 16 (-30) frente al 2 y el 3 (100 + 50 = 150): (-30 - 150) / 150 = -120 %.
    body = _custom(client, company, "2026-03-10", "2026-03-16", "2026-03-02", "2026-03-03").json()

    assert (body["previous"]["date_from"], body["previous"]["date_to"]) == ("2026-03-02",
                                                                           "2026-03-03")
    (eur,) = body["changes"]
    assert Decimal(eur["net_sales"]["value"]) == Decimal("-120")
    assert body["length_warning"] == (
        "Los dos periodos no duran lo mismo: 7 días frente a 2. La variación compara los "
        "totales tal cual.")


def test_periods_of_the_same_length_have_no_warning(client, company):
    body = _custom(client, company, "2026-03-10", "2026-03-11", "2026-03-02", "2026-03-03").json()
    assert body["changes"] is not None
    assert body["length_warning"] is None


@pytest.mark.parametrize("compare_from, compare_to, fragment", [
    ("2026-03-01", "2026-03-03", "los datos empiezan el 02/03/2026"),
    ("2026-03-10", "2026-03-17", "los datos llegan hasta el 16/03/2026"),
])
def test_other_dates_that_the_data_do_not_cover_are_not_compared(client, company, compare_from,
                                                                 compare_to, fragment):
    body = _custom(client, company, "2026-03-10", "2026-03-16", compare_from, compare_to).json()
    assert body["previous"] is None and body["changes"] is None
    assert body["length_warning"] is None
    assert fragment in body["comparison_unavailable_reason"]
    assert "el periodo elegido" in body["comparison_unavailable_reason"]


def test_a_custom_comparison_needs_both_dates_in_order(client, company):
    url = f"/companies/{company.id}/indicators"
    params = {"date_from": "2026-03-10", "date_to": "2026-03-16", "compare": "custom"}

    missing = client.get(url, params=params | {"compare_from": "2026-03-02"})
    backwards = _custom(client, company, "2026-03-10", "2026-03-16", "2026-03-05", "2026-03-02")

    assert missing.status_code == 422 and "las dos fechas" in missing.text
    assert backwards.status_code == 422 and "anterior a su inicio" in backwards.text
