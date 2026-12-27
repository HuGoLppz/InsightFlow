"""Devoluciones, anulaciones y descuentos (IMPROVEMENTS.md, mejora 11; D78). Los casos se
calculan a mano."""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
PERIOD = {"date_from": "2025-01-01", "date_to": "2025-03-31"}
SALE, RETURN, CANCELLATION, DISCOUNT = (LineType.SALE, LineType.RETURN, LineType.CANCELLATION,
                                        LineType.DISCOUNT)


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)
    return company


@pytest.fixture
def add(db, company, make_batch, make_line):
    """`times` líneas iguales de una carga confirmada: por defecto, ventas de «A» en enero."""
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def line(kind, amount, product="A", *, times=1, day=date(2025, 1, 15), hour=12, **extra):
        for _ in range(times):
            row = next(rows)
            make_line(batch, row=row, line_type=kind, amount=Decimal(amount), product_ref=product,
                      transaction_date=datetime(day.year, day.month, day.day, hour, tzinfo=MADRID),
                      **{"document_id": f"F{row}", "quantity": Decimal(1), "currency": "EUR",
                         "country_code": "ES"} | extra)
    return line


@pytest.fixture
def returns(client, company):
    def get(path="", **params):
        response = client.get(f"/companies/{company.id}/returns{path}",
                              params=PERIOD | {"currency": "EUR"} | params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


def figures(item, *names):
    """Las cifras como números: «10.0000» y «10» son la misma."""
    return [None if item[n] is None else Decimal(item[n]) for n in names]


MONEY = ("sales", "returned", "cancelled", "discounts", "net_sales")


def test_sales_minus_what_is_undone_are_the_net_sales_of_the_panel(add, returns, client, company):
    add(SALE, "20.00", times=10)
    add(RETURN, "-15.00")
    add(CANCELLATION, "-25.00")
    add(DISCOUNT, "-8.00", None)
    add(LineType.SHIPPING, "5.00", None)
    add(LineType.FEE, "-3.00", None)
    add(LineType.OTHER, "99.00")
    add(SALE, "50.00", day=date(2025, 4, 1))            # Fuera del periodo.

    body = returns()

    (eur,) = body["by_currency"]
    assert figures(eur, *MONEY) == [200, 15, 25, 8, 152]
    assert (eur["sale_lines"], eur["rate_pct"], eur["price_discounts"]) == (10, "20.0", None)
    panel = client.get(f"/companies/{company.id}/indicators", params=PERIOD).json()
    assert Decimal(panel["current"]["by_currency"][0]["net_sales"]["value"]) == Decimal(eur["net_sales"])
    assert set(body["definitions"]) == {"sales", "returned", "rate", "discounts", "price_discounts"}


@pytest.mark.parametrize("sales, amount, undone, rate", [
    (10, "10.00", "-1.05", "1.1"),                      # 1,05 %: se redondea hacia arriba.
    (9, "10.00", "-1.00", None),                        # Menos de 10 ventas.
    (10, "10.00", "-150.00", "150.0"),                  # Lo vendido era de antes.
    (10, "0.00", "-5.00", None),                        # Nada entre lo que dividir.
])
def test_the_rate(add, returns, sales, amount, undone, rate):
    add(SALE, amount, times=sales)
    add(RETURN, undone)
    assert returns()["by_currency"][0]["rate_pct"] == rate
    assert returns("/products")["items"][0]["rate_pct"] == rate


def test_price_discounts_are_only_those_of_sales(add, returns):
    add(SALE, "18.00", discount_amount=Decimal("2.00"))
    add(SALE, "10.00")                                  # Sin el dato: no suma nada.
    add(SALE, "9.00", "B", discount_amount=Decimal("0"))
    add(RETURN, "-18.00", discount_amount=Decimal("2.00"))
    add(CANCELLATION, "-9.00", discount_amount=Decimal("1.00"))
    add(SALE, "5.00", "C", currency="USD")

    eur, usd = returns()["by_currency"]

    assert figures(eur, "price_discounts", "discounts", "sales", "net_sales") == [2, 0, 37, 10]
    assert usd["price_discounts"] is None               # No hay dato, no es que sea 0.


def test_each_month_has_its_figures(add, returns):
    add(SALE, "10.00", times=10)
    add(RETURN, "-5.00", day=date(2025, 1, 31), hour=23)
    add(CANCELLATION, "-7.00", day=date(2025, 3, 1), hour=0)        # En UTC, aún febrero.
    add(DISCOUNT, "-2.00", None, day=date(2025, 3, 2))
    add(SALE, "3.00", day=date(2025, 3, 2), discount_amount=Decimal("1.00"))

    body = returns("/evolution", granularity="month")

    assert (body["currency"], body["granularity"]) == ("EUR", "month")
    assert [(p["period_start"], *figures(p, "sales", "returned", "cancelled", "discounts",
                                         "price_discounts", "rate_pct")) for p in body["points"]] == [
        ("2025-01-01", 100, 5, 0, 0, None, 5), ("2025-02-01", 0, 0, 0, 0, None, None),
        ("2025-03-01", 3, 0, 7, 2, 1, None)]


def test_the_products_with_something_undone_or_discounted(add, returns):
    add(SALE, "10.00", "A", times=10, product_name="Taza")
    add(RETURN, "-30.00", "A", product_name="Taza rota")
    add(CANCELLATION, "-1.00", "A", product_name="Taza")
    add(SALE, "168.00", "B")                            # Una venta y su anulación: sin tasa.
    add(CANCELLATION, "-168.00", "B")
    add(SALE, "10.00", "C", times=12)                   # Nada que contar.
    add(SALE, "9.00", "D", discount_amount=Decimal("1.00"))
    add(RETURN, "-4.00", None)                          # Sin código: no está en la lista.
    add(CANCELLATION, "-2.00", None)
    add(DISCOUNT, "-8.00", "VALE")                      # No es de ningún producto (D34).

    items = returns("/products")["items"]

    assert [(i["product_ref"], i["product_name"], i["sale_lines"], i["rate_pct"],
             *figures(i, "sales", "returned", "cancelled", "price_discounts")) for i in items] == [
        ("B", None, 1, None, 168, 0, 168, None), ("A", "Taza", 10, "31.0", 100, 30, 1, None),
        ("D", None, 1, None, 9, 0, 0, 1)]
    assert Decimal(returns()["by_currency"][0]["undone_without_product"]) == 6


@pytest.mark.parametrize("order, expected", [
    ("amount", ["few", "big", "a", "b", "off"]),
    ("rate", ["a", "b", "big", "few", "off"]),          # Los que no tienen tasa, al final.
    ("price_discounts", ["b", "off", "a", "big", "few"]),   # 10 × 3 y 4; los demás, sin dato.
])
def test_each_order_goes_by_pages(add, returns, order, expected):
    add(SALE, "100.00", "big", times=10)
    add(RETURN, "-50.00", "big")                        # 5 %
    for product, discount in (("b", "3.00"), ("a", None)):          # Empatan en importe y tasa.
        add(SALE, "1.00", product, times=10, discount_amount=discount and Decimal(discount))
        add(RETURN, "-5.00", product)                   # 50 %
    add(CANCELLATION, "-70.00", "few")
    add(SALE, "1.00", "off", discount_amount=Decimal("4.00"))

    seen, cursor = [], None
    while True:
        page = returns("/products", order=order, limit=2, **({"cursor": cursor} if cursor else {}))
        seen += [i["product_ref"] for i in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
        assert len(page["items"]) == 2

    assert seen == expected


def test_the_categories_group_their_text(add, returns):
    add(SALE, "10.00", "A", times=9, product_category="Hogar")
    add(SALE, "10.00", "B", product_category=" HOGAR ")
    add(RETURN, "-20.00", "A", product_category="hogar")
    add(CANCELLATION, "-30.00", "C")
    add(SALE, "5.00", "D", product_category="Ropa", discount_amount=Decimal("1.00"))
    add(DISCOUNT, "-8.00", None, product_category="Vales")

    body = returns("/categories")

    assert [(c["key"], c["category"], c["rate_pct"],
             *figures(c, "sales", "returned", "cancelled", "price_discounts"))
            for c in body["categories"]] == [
        ("none", None, None, 0, 0, 30, None), ("label:hogar", "Hogar", "20.0", 100, 20, 0, None),
        ("label:ropa", "Ropa", None, 5, 0, 0, 1)]


def test_a_place_and_a_currency_count_only_their_lines(add, returns):
    add(SALE, "10.00", times=10)
    add(RETURN, "-1.00")
    add(RETURN, "-2.00", "F", country_code="FR")
    add(RETURN, "-4.00", "U", currency="USD")

    france = {"country": "FR"}
    assert figures(returns(**france)["by_currency"][0], "sales", "returned") == [0, 2]
    assert [i["product_ref"] for i in returns("/products", **france)["items"]] == ["F"]
    assert figures(returns("/evolution", **france)["points"][0], "returned") == [2]
    assert figures(returns("/categories", **france)["categories"][0], "returned") == [2]
    assert [b["currency"] for b in returns()["by_currency"]] == ["EUR", "USD"]
    assert [i["product_ref"] for i in returns("/products", currency="USD")["items"]] == ["U"]
    assert figures(returns("/evolution", currency="USD")["points"][0], "returned") == [4]
    assert figures(returns("/categories", currency="USD")["categories"][0], "returned") == [4]


@pytest.mark.parametrize("path, params, message", [
    ("", {"date_to": "2024-12-31"}, "es anterior a su inicio"),
    ("/evolution", {"date_from": "2020-01-01", "granularity": "day"}, "más de 1000 puntos"),
    ("/products", {"order": "precio"}, "Orden"),
    ("/products", {"cursor": "basura"}, "cursor no es válido"),
])
def test_bad_requests_are_explained_in_spanish(client, company, path, params, message):
    response = client.get(f"/companies/{company.id}/returns{path}",
                          params=PERIOD | {"currency": "EUR"} | params)
    assert response.status_code == 422
    assert message in str(response.json()["detail"])


def test_a_cursor_is_only_for_its_list(add, client, company, returns):
    add(RETURN, "-1.00", "A")
    add(RETURN, "-1.00", "B")
    cursor = returns("/products", limit=1)["next_cursor"]
    response = client.get(f"/companies/{company.id}/returns/products",
                          params=PERIOD | {"currency": "EUR", "order": "rate", "cursor": cursor})
    assert response.status_code == 422


@pytest.mark.parametrize("params, expected", [
    ({"order": "name"}, ["a", "b", "c"]),                       # Sin nombre, al final.
    ({"order": "name", "direction": "desc"}, ["b", "a", "c"]),
    ({"order": "sales", "direction": "asc"}, ["c", "b", "a"]),
    ({"order": "returned"}, ["c", "a", "b"]),
    ({"order": "cancelled"}, ["b", "a", "c"]),
    ({"order": "rate", "direction": "asc"}, ["a", "b", "c"]),   # «c», sin tasa.
])
def test_the_returned_products_by_any_column(add, returns, params, expected):
    add(SALE, "3.00", "a", times=10, product_name="Alfa")
    add(RETURN, "-3.00", "a", product_name="Alfa")              # 10 %
    add(SALE, "2.00", "b", times=10, product_name="beta")
    add(CANCELLATION, "-4.00", "b", product_name="beta")        # 20 %
    add(SALE, "1.00", "c")
    add(RETURN, "-9.00", "c")

    seen, cursor = [], None
    while True:
        page = returns("/products", limit=1, **params, **({"cursor": cursor} if cursor else {}))
        seen += [i["product_ref"] for i in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert seen == expected
    assert Decimal(returns("/products", order="returned")["items"][0]["undone"]) == 9
