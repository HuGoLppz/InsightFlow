"""La pantalla «Hoy» (D125 a D127 y D131). Importes contados a mano; quien pregunta es lector."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.models import Alert, SalesTarget, StockItem, StockSnapshot, TargetScope
from app.services.imports.canonical import LineType
from tests.api.test_cohorts import company, sell  # noqa: F401  (fixtures)

pytestmark = pytest.mark.db

NOV, NOV_BEFORE = {"date_from": "2026-11-01", "date_to": "2026-11-10"}, {"compare": "year"}


@pytest.fixture
def today(client, company):  # noqa: F811
    def get(what, status=200, **params):
        response = client.get(f"/companies/{company.id}/today/{what}", params=params)
        assert response.status_code == status, response.text
        return response.json()
    return get


@pytest.fixture
def add(sell):  # noqa: F811
    def one(day, amount, **extra):
        sell(["c"], day, amount=Decimal(amount), **extra)
    return one


# --- Qué sube y qué baja en cada tienda ----------------------------------------------------

def cells(row):
    return [(c["net_sales"], c["previous"], c["change_pct"] and Decimal(c["change_pct"]), c["level"])
            for c in row["cells"]]


def test_each_category_is_compared_in_all_the_stores_and_in_each_one(add, today):
    before, now = date(2025, 11, 1), date(2026, 11, 3)
    for day, store, category, amount in [
            (before, "Centro", "Abrigos", "100"), (now, "Centro", "Abrigos", "140"),
            (before, "Norte", "Abrigos", "100"), (now, "norte ", "abrigos", "60"),
            (before, "Centro", "Punto", "50"), (now, "Centro", "Punto", "51"),
            (now, "Norte", "Punto", "9")]:
        add(day, amount, store=store, product_category=category, product_ref=category.upper())

    body = today("movers", **NOV, **NOV_BEFORE)
    block = body["by_currency"][0]

    assert body["comparison"]["date_from"] == "2025-11-01"
    assert (block["rows_are"], block["more_rows"], block["more_stores"]) == ("category", 0, 0)
    assert [s["name"] for s in block["stores"]] == ["Centro", "Norte"]
    assert [r["name"] for r in block["rows"]] == ["Abrigos", "Punto"]
    # Primero todas las tiendas; después, una a una.
    assert cells(block["rows"][0]) == [("200.0000", "200.0000", 0, 0), ("140.0000", "100.0000", 40, 3),
                                       ("60.0000", "100.0000", -40, -3)]
    assert cells(block["rows"][1]) == [("60.0000", "50.0000", 20, 2), ("51.0000", "50.0000", 2, 0),
                                       ("9.0000", "0", None, None)]
    # El mismo cambio en dinero (D135): lo que antes no se vendía también lo tiene.
    changes = [[Decimal(c["change"]) for c in row["cells"]] for row in block["rows"]]
    assert changes == [[0, 40, -40], [10, 1, 9]]
    assert set(body["definitions"]) == {"movers", "level"}


@pytest.mark.parametrize("now, level", [("102.94", 0), ("103", 1), ("114.94", 1), ("115", 2),
                                        ("135", 3), ("97", -1), ("85", -2), ("65", -3)])
def test_the_colour_steps_are_at_3_15_and_35_per_cent_of_what_is_shown(add, today, now, level):
    add(date(2025, 11, 1), "100", product_category="A", product_ref="1")
    add(date(2026, 11, 3), now, product_category="A", product_ref="1")
    row = today("movers", **NOV, **NOV_BEFORE)["by_currency"][0]["rows"][0]
    assert row["cells"][0]["level"] == level


def test_with_one_store_there_is_only_the_total(add, today):
    add(date(2026, 11, 3), "10", product_category="A", product_ref="1", store="Centro")
    block = today("movers", **NOV)["by_currency"][0]
    assert (block["stores"], len(block["rows"][0]["cells"])) == ([], 1)
    # Sin otro periodo no hay cambio, ni en dinero ni en porcentaje.
    assert (block["rows"][0]["cells"][0]["change"], block["rows"][0]["cells"][0]["change_pct"]) == (None, None)


def test_without_categories_the_rows_are_the_products(add, today):
    add(date(2026, 11, 3), "10", product_ref="T-1", product_name="Taza")
    block = today("movers", **NOV)["by_currency"][0]
    assert (block["rows_are"], [(r["key"], r["name"]) for r in block["rows"]]) == (
        "product", [("T-1", "Taza")])


def test_without_another_period_it_gives_the_sales_and_says_why(add, today):
    add(date(2026, 11, 3), "10", product_category="A", product_ref="1")
    body = today("movers", **NOV, **NOV_BEFORE)
    assert "no cubren entero" in body["comparison"]["unavailable_reason"]
    assert cells(body["by_currency"][0]["rows"][0]) == [("10.0000", None, None, None)]


def test_only_the_eight_categories_and_five_stores_that_sell_most(add, today):
    for n in range(10):
        add(date(2026, 11, 3), str(100 - n), product_category=f"C{n}", product_ref=str(n),
            store=f"S{min(n, 6)}")
    block = today("movers", **NOV)["by_currency"][0]
    assert ([r["name"] for r in block["rows"]], block["more_rows"]) == ([f"C{n}" for n in range(8)], 2)
    # S6 vende 94 + 93 + 92 + 91: la que más.
    assert ([s["name"] for s in block["stores"]], block["more_stores"]) == (
        ["S6", "S0", "S1", "S2", "S3"], 2)


def test_the_filters_apply_and_discounts_are_of_no_category(add, today):
    add(date(2026, 11, 3), "10", product_category="A", product_ref="1", country_code="ES")
    add(date(2026, 11, 3), "90", product_category="A", product_ref="1", country_code="FR")
    add(date(2026, 11, 3), "-5", kind=LineType.DISCOUNT, country_code="ES")
    block = today("movers", **NOV, country="ES")["by_currency"][0]
    assert cells(block["rows"][0])[0][0] == "10.0000"


# --- El mes, día a día ---------------------------------------------------------------------

def target(db, company, amount, month=date(2026, 11, 1)):  # noqa: F811
    db.add(SalesTarget(company_id=company.id, scope=TargetScope.COMPANY, place_key="", month=month,
                       currency="EUR", amount=Decimal(amount)))
    db.flush()


def test_the_month_adds_up_day_by_day_next_to_the_whole_month_of_last_year(db, company, add, today):  # noqa: F811
    add(date(2025, 11, 1), "50")
    add(date(2025, 11, 4), "10")
    add(date(2025, 11, 30), "40")
    add(date(2026, 11, 1), "30")
    add(date(2026, 11, 2), "25")
    add(date(2026, 11, 5), "45")
    target(db, company, "200")

    body = today("pace", date_from="2026-11-01", date_to="2026-11-05", compare="year")
    block = body["by_currency"][0]
    points = block["points"]

    assert (body["whole_month"], len(points)) == (True, 30)
    assert points[0] == {"day": "2026-11-01", "previous_day": "2025-11-01",
                         "net_sales": "30.0000", "previous": "50.0000"}
    assert [p["net_sales"] and Decimal(p["net_sales"]) for p in points[:6]] == [30, 55, 55, 55, 100, None]
    assert Decimal(points[29]["previous"]) == 100
    # Por encima desde el día 2 (55 frente a 50); el 4, 55 frente a 60; desde el 5, 100 frente a 60.
    assert (block["since"], Decimal(block["difference"]), Decimal(block["target"])) == (
        "2026-11-05", 40, 200)


def test_other_periods_are_compared_day_by_day_without_target(db, company, add, today):  # noqa: F811
    add(date(2026, 10, 1), "5")
    add(date(2026, 11, 12), "7")
    target(db, company, "200")
    body = today("pace", date_from="2026-11-10", date_to="2026-11-12", compare="previous")
    block = body["by_currency"][0]
    assert (body["whole_month"], block["target"], block["since"]) == (False, None, "2026-11-12")
    assert [Decimal(p["net_sales"]) for p in block["points"]] == [0, 0, 7]


def test_with_a_filter_there_is_no_company_target_and_without_comparison_only_one_line(
        db, company, add, today):  # noqa: F811
    add(date(2026, 11, 2), "7", store="Centro")
    target(db, company, "200")
    block = today("pace", **NOV, store="label:centro")["by_currency"][0]
    assert (block["target"], block["difference"], block["points"][0]["previous"]) == (None, None, None)


def test_too_many_days_are_rejected(today):
    today("pace", 422, date_from="2020-01-01", date_to="2026-11-05")


# --- Qué mirar esta semana -----------------------------------------------------------------

def test_without_sales_there_is_nothing_to_look_at(today):
    assert today("attention") == {"currency": None, "items": []}


def test_a_kind_with_nothing_is_not_listed(add, today):
    add(date(2026, 11, 2), "7")
    assert today("attention") == {"currency": "EUR", "items": []}


def test_one_item_of_each_kind_in_a_fixed_order(db, company, dev_user, add, sell, today):  # noqa: F811
    last = date(2026, 11, 30)
    # «lost» y su producto L compraban cada 10 días y llevan más de 30 sin hacerlo.
    for back in (60, 70, 80):
        sell(["lost"], last - timedelta(days=back), product_ref="L", quantity=Decimal(1))
    # «less» compró 100 hace un año y ahora 40.
    sell(["less"], date(2025, 11, 10), amount=Decimal(100), product_ref="K", quantity=Decimal(1))
    sell(["less"], last, amount=Decimal(40), product_ref="K", quantity=Decimal(90))
    sell(["less"], date(2025, 8, 1), product_ref="K", quantity=Decimal(1))
    snapshot = StockSnapshot(company_id=company.id, created_by=dev_user.id, filename="x.csv",
                             snapshot_date=date(2026, 12, 1), currency="EUR", reading={})
    db.add(snapshot)
    db.flush()
    db.add(StockItem(snapshot_id=snapshot.id, company_id=company.id, store_key="none",
                     product_ref="K", quantity=Decimal(5)))
    for month, kind in ((10, "sales_drop"), (11, "returns_up")):
        db.add(Alert(company_id=company.id, kind=kind, currency="EUR", period=date(2026, month, 1),
                     created_at=datetime(2026, 12, month, tzinfo=timezone.utc),
                     data={"value": "30.00", "reference": "10.00"}))
    db.flush()

    items = today("attention")["items"]

    assert [(i["kind"], i["count"]) for i in items] == [
        ("alert", 2), ("stock", 1), ("lapsing", 1), ("declining", 1), ("stopping", 1)]
    assert items[0]["alert"]["kind"] == "returns_up"            # El más reciente.
    assert items[1]["coverage_days"] == 14

    # Con un filtro por país, ni avisos (son de toda la empresa) ni existencias.
    assert [i["kind"] for i in today("attention", country="ES")["items"]] == [
        "lapsing", "declining", "stopping"]


def test_the_alerts_are_never_the_saved_ones(db, company, add, today):  # noqa: F811
    add(date(2026, 11, 2), "7")
    today("attention")
    db.add(Alert(company_id=company.id, kind="no_data", currency="", period=date(2026, 11, 2), data={}))
    db.flush()
    assert [i["kind"] for i in today("attention")["items"]] == ["alert"]
