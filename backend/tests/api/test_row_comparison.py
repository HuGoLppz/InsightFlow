"""Comparar cada fila de una lista o de un informe con otro periodo (D120). Calculado a mano."""

import csv
import io
import itertools
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

FEB = {"date_from": "2026-02-01", "date_to": "2026-02-28"}
JANUARY = {"compare": "custom", "compare_from": "2026-01-01", "compare_to": "2026-01-31"}
EUR = {"currency": "EUR"}


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    """Enero: A 100 (Ana, Centro), B 50 (Beto, Norte), C 40 (Ana, Centro) y 9 GBP.
    Febrero: A 150 (Ana, Centro), B 20 (Ana, Norte), D 30 (Carla, Centro) y un vale de -5."""
    company = make_company()
    join(dev_user, company, Role.OWNER)
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def add(month, day, ref, amount, customer, store, country="ES", **extra):
        row = next(rows)
        make_line(batch, row=row, **{
            "transaction_date": datetime(2026, month, day, 12, tzinfo=timezone.utc),
            "document_id": f"F{row}", "product_ref": ref, "product_name": f"Producto {ref}",
            "product_category": {"A": "Cocina", "B": "Baño", "C": "Jardín"}.get(ref),
            "quantity": Decimal(1), "amount": Decimal(amount), "customer_ref": customer,
            "store": store, "country_code": country, "region": store, "currency": "EUR"} | extra)
    add(1, 1, "A", 100, "ana", "Centro")
    add(1, 9, "B", 50, "beto", "Norte", "FR")
    add(1, 10, "C", 40, "ana", "Centro", product_name="Nombre viejo")
    add(1, 11, "A", 9, "ana", "Centro", currency="GBP")
    add(2, 3, "A", 150, "ana", "Centro")
    add(2, 4, "B", 20, "ana", "Norte", "PT")
    add(2, 5, "D", 30, "carla", "Centro")
    add(2, 28, None, -5, "ana", "Centro", line_type=LineType.DISCOUNT, quantity=None,
        product_name=None)
    db.commit()
    return company


@pytest.fixture
def ask(client, company):
    def get(path, status=200, **params):
        response = client.get(f"/companies/{company.id}/{path}", params=FEB | params)
        assert response.status_code == status, response.text
        return response
    return get


def figures(row):
    c = row["compared"]
    pct = c["change_pct"]
    return (Decimal(row["net_sales"]), Decimal(c["previous"]), Decimal(c["change"]),
            None if pct is None else round(Decimal(pct), 1))


def test_products_say_how_much_each_one_changed(ask):
    page = ask("products", **EUR, **JANUARY).json()
    assert {p["product_ref"]: figures(p) for p in page["items"]} == {
        "A": (150, 100, 50, 50), "D": (30, 0, 30, None), "B": (20, 50, -30, -60),
        "C": (0, 40, -40, -100)}
    gone = page["items"][-1]
    assert (gone["product_ref"], gone["product_name"], Decimal(gone["units"]), gone["abc_group"]) == (
        "C", "Nombre viejo", 0, None)


def test_the_differences_add_up_to_that_of_the_total(ask):
    summary = ask("products/summary", **JANUARY).json()
    assert summary["comparison"] == {"date_from": "2026-01-01", "date_to": "2026-01-31",
                                     "unavailable_reason": None,
                                     "length_warning": summary["comparison"]["length_warning"]}
    assert "28 días frente a 31" in summary["comparison"]["length_warning"]
    blocks = {b["currency"]: b for b in summary["by_currency"]}
    assert figures(blocks["EUR"])[:3] == (200, 190, 10)
    # Una moneda sin ventas en este periodo también está.
    assert figures(blocks["GBP"])[:3] == (0, 9, -9)
    items = ask("products", **EUR, **JANUARY).json()["items"]
    assert sum(Decimal(p["compared"]["change"]) for p in items) == 10
    assert [p["product_ref"] for p in ask("products", currency="GBP", **JANUARY).json()["items"]] == ["A"]


@pytest.mark.parametrize("direction, expected", [("asc", ["C", "B", "D", "A"]),
                                                 ("desc", ["A", "D", "B", "C"])])
def test_products_by_their_difference_in_pages(ask, direction, expected):
    seen, cursor = [], {}
    while cursor is not None:
        page = ask("products", **EUR, **JANUARY, order="change", direction=direction, limit=1,
                   **cursor).json()
        seen += [p["product_ref"] for p in page["items"]]
        cursor = {"cursor": page["next_cursor"]} if page["next_cursor"] else None
    assert seen == expected


@pytest.mark.parametrize("path, params, rows, name, expected", [
    ("categories", {}, "categories", "category", {
        "Cocina": (150, 100, 50), "Baño": (20, 50, -30), "Jardín": (0, 40, -40), None: (30, 0, 30)}),
    ("countries", {}, "countries", "country_code", {
        "ES": (175, 140, 35), "FR": (0, 50, -50), "PT": (20, 0, 20)}),
    ("regions", {}, "regions", "country_key", {
        "ES": (175, 140, 35), "FR": (0, 50, -50), "PT": (20, 0, 20)}),
    ("origins", {"dimension": "store"}, "origins", "name", {
        "Centro": (175, 140, 35), "Norte": (20, 50, -30)}),
])
def test_the_lists_that_come_whole(ask, path, params, rows, name, expected):
    body = ask(path, **params, **JANUARY).json()
    block = next(b for b in body["by_currency"] if b["currency"] == "EUR")
    assert {row[name]: figures(row)[:3] for row in block[rows]} == expected
    assert sum(Decimal(r["compared"]["change"]) for r in block[rows]) == Decimal(
        block["compared"]["change"])
    assert body["comparison"]["date_from"] == "2026-01-01"
    gone = next((r for r in block[rows] if Decimal(r["net_sales"]) == 0), None)
    if gone and "orders" in gone:
        assert (gone["orders"], gone["customers"]) == (0, 0)


def test_without_asking_nothing_is_compared(ask):
    page = ask("products", **EUR).json()
    assert [p["product_ref"] for p in page["items"]] == ["A", "D", "B"]
    assert {p["compared"] for p in page["items"]} == {None}
    assert ask("categories").json()["comparison"] is None


@pytest.mark.parametrize("path, params", [
    ("products", EUR | {"order": "change"}), ("categories", {}), ("countries", {}), ("regions", {}),
    ("origins", {"dimension": "store"}), ("segments/customers", EUR)])
def test_without_data_for_the_other_period_there_is_no_comparison(ask, path, params):
    plain = {k: v for k, v in params.items() if k != "order"}
    assert (ask(path, **params, compare="year").json() | {"comparison": None}
            == ask(path, **plain).json() | {"comparison": None})
    reason = ask("products/summary", compare="year").json()["comparison"]["unavailable_reason"]
    assert "los datos empiezan el 01/01/2026" in reason


def test_other_dates_need_both(ask):
    ask("products", 422, **EUR, compare="custom", compare_from="2026-01-01")


def test_customers_who_bought_before_and_not_now(ask):
    page = ask("segments/customers", **EUR, **JANUARY).json()
    items = page["items"]
    assert page["comparison"]["date_from"] == "2026-01-01"
    assert [(c["customer_ref"], Decimal(c["monetary"]), Decimal(c["compared"]["previous"]),
             Decimal(c["compared"]["change"])) for c in items] == [
        ("ana", 165, 140, 25), ("carla", 30, 0, 30), ("beto", 0, 50, -50)]
    gone = items[-1]
    assert (gone["last_purchase"], gone["recency_days"], gone["frequency"], gone["r_score"],
            gone["segment"]) == (None, None, 0, None, None)


@pytest.mark.parametrize("order", ["net_sales", "orders", "last_purchase", "customer", "recency", "r",
                                   "f", "m", "segment", "change"])
@pytest.mark.parametrize("direction", ["asc", "desc"])
def test_customers_in_pages_by_any_column(ask, order, direction):
    asked = EUR | JANUARY | {"order": order, "direction": direction}
    whole = [c["customer_ref"] for c in ask("segments/customers", **asked).json()["items"]]
    seen, cursor = [], {}
    while cursor is not None:
        page = ask("segments/customers", **asked, limit=1, **cursor).json()
        seen += [c["customer_ref"] for c in page["items"]]
        cursor = {"cursor": page["next_cursor"]} if page["next_cursor"] else None
    assert seen == whole and sorted(seen) == ["ana", "beto", "carla"]
    if order == "change":
        assert seen == (["beto", "ana", "carla"] if direction == "asc" else ["carla", "ana", "beto"])


# --- Informes a medida ------------------------------------------------------------

def report(response, currency="EUR"):
    return next(b for b in response.json()["by_currency"] if b["currency"] == currency)


def test_a_report_compares_every_figure(ask):
    response = ask("reports/run", group=["product"], figure=["net_sales", "orders", "last_sale"],
                   **JANUARY)
    block = report(response)
    rows = {r["groups"][0]["label"]: r for r in block["rows"]}
    changes = {label: (Decimal(r["values"]["net_sales"]), Decimal(r["previous"]["net_sales"]),
                       Decimal(r["change"]["net_sales"]), r["previous"]["orders"], r["change"]["orders"])
               for label, r in rows.items()}
    assert changes == {
        "Producto A": (150, 100, 50, "1", "0"), "Producto D": (30, 0, 30, "0", "1"),
        "Producto B": (20, 50, -30, "1", "0"), "Nombre viejo": (0, 40, -40, "1", "-1"),
        "Descuentos": (-5, 0, -5, "0", "0")}
    assert "last_sale" not in rows["Producto A"]["change"]
    assert rows["Nombre viejo"]["values"]["last_sale"] is None
    assert Decimal(rows["Producto B"]["change_pct"]["net_sales"]) == -60
    assert Decimal(block["total_previous"]["net_sales"]) == 190
    assert Decimal(block["total_change"]["net_sales"]) == 5
    assert Decimal(report(response, "GBP")["total_change"]["net_sales"]) == -9
    assert response.json()["comparison"]["date_from"] == "2026-01-01"


def test_a_report_sorted_by_the_difference(ask):
    asked = {"group": ["product"], "figure": ["net_sales"], "sort": "change_net_sales"}
    block = report(ask("reports/run", **asked, direction="asc", rows=2, **JANUARY))
    assert [r["groups"][0]["label"] for r in block["rows"]] == ["Nombre viejo", "Producto B"]
    # Sin comparación, el orden es el de la propia cifra.
    block = report(ask("reports/run", **asked, direction="asc"))
    assert [r["groups"][0]["label"] for r in block["rows"]][0] == "Descuentos"
    ask("reports/run", 422, **asked | {"sort": "change_last_sale", "figure": ["last_sale"]})


def test_months_go_with_their_pair(ask):
    block = report(ask("reports/run", group=["month"], figure=["net_sales"], **JANUARY))
    (row,) = block["rows"]
    assert (row["groups"][0]["label"], row["groups"][0]["compared_with"]) == (
        "febrero de 2026", "enero de 2026")
    assert Decimal(row["change"]["net_sales"]) == 5


def test_what_is_left_over_of_a_longer_period_has_its_own_row(ask):
    block = report(ask("reports/run", group=["month"], figure=["net_sales"], date_from="2026-01-01",
                       date_to="2026-01-31", compare="custom", compare_from="2026-01-01",
                       compare_to="2026-02-28"))
    assert [(r["groups"][0]["label"], r["groups"][0]["compared_with"], Decimal(r["values"]["net_sales"]),
             Decimal(r["previous"]["net_sales"])) for r in block["rows"]] == [
        ("enero de 2026", "enero de 2026", 190, 190), ("febrero de 2026", "febrero de 2026", 0, 195)]
    assert len({r["groups"][0]["key"] for r in block["rows"]}) == 2


def test_pairs_of_time_with_the_year_before():
    from app.services.custom_reports import paired_starts
    from app.services.indicators import Comparison
    now = paired_starts("day", Comparison.YEAR, [date(2024, 2, 28), date(2024, 2, 29), date(2024, 3, 1)],
                        [date(2023, 2, 28), date(2023, 3, 1)])
    # El 29 de febrero no tiene pareja, y marzo no se desplaza.
    assert now == {date(2023, 2, 28): date(2024, 2, 28), date(2023, 3, 1): date(2024, 3, 1)}
    after = paired_starts("day", Comparison.YEAR, [date(2025, 2, 28), date(2025, 3, 1)],
                          [date(2024, 2, 28), date(2024, 2, 29), date(2024, 3, 1)])
    assert after == {date(2024, 2, 28): date(2025, 2, 28), date(2024, 3, 1): date(2025, 3, 1)}
    weeks = paired_starts("week", Comparison.YEAR, [date(2025, 12, 29), date(2026, 1, 5)],
                          [date(2024, 12, 30), date(2025, 1, 6)])
    assert weeks == {date(2024, 12, 30): date(2025, 12, 29), date(2025, 1, 6): date(2026, 1, 5)}


# --- Descargas ----------------------------------------------------------------------

def table(response):
    return list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";"))


@pytest.mark.parametrize("path, params, first, name", [
    ("products/export", {}, "Código", "C"), ("categories/export", {}, "Categoría", "Jardín"),
    ("countries/export", {}, "Código ISO", "FR"), ("regions/export", {}, "Código ISO", "FR"),
    ("segments/customers/export", {}, "Cliente", "beto"),
    ("reports/export", {"group": ["product"], "figure": ["net_sales"]}, "Código", "C")])
def test_the_files_have_the_comparison(ask, path, params, first, name):
    asked = params | ({} if path.startswith("reports") else EUR)
    rows = table(ask(path, **asked, **JANUARY))
    gone = next(r for r in rows if r[first] == name)
    before = {"C": "40", "Jardín": "40", "FR": "50", "beto": "50"}[name]
    assert (gone["Ventas netas"], gone["Ventas netas (antes)"], gone["Ventas netas (diferencia)"],
            gone["Ventas netas (variación %)"]) == ("0,00", f"{before},00", f"-{before},00", "-100")
    assert "Ventas netas (antes)" not in table(ask(path, **asked))[0]
    assert "Ventas netas (antes)" not in table(ask(path, **asked, compare="year"))[0]


def test_the_store_file_has_the_comparison(ask):
    rows = table(ask("origins/export", dimension="store", **EUR, **JANUARY))
    assert [(r["Tienda"], r["Ventas netas (diferencia)"]) for r in rows] == [
        ("Centro", "35,00"), ("Norte", "-30,00")]
