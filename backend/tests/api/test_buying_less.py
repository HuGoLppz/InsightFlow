"""Qué deja de comprar cada cliente que sigue comprando (D121). El último día con ventas de la
empresa es el 31/12/2025, y sus datos empiezan el 1/10/2024."""

import itertools
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
END, START = date(2025, 12, 31), date(2024, 10, 1)


def ago(*days):
    return [END - timedelta(days=d) for d in days]


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Mayorista")
    join(dev_user, company, Role.OWNER)
    return company


@pytest.fixture
def first():
    """El primer día con datos: justo los 15 meses que hacen falta."""
    return START


@pytest.fixture
def sell(db, company, make_batch, make_line, first):
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def add(customer, product, *days, amount="10.00", kind=LineType.SALE, **extra):
        for day in days:
            row = next(rows)
            make_line(batch, row=row, line_type=kind, amount=Decimal(amount), customer_ref=customer,
                      product_ref=product, product_name=product and f"Producto {product}",
                      transaction_date=datetime(day.year, day.month, day.day, 12, tzinfo=MADRID),
                      **{"document_id": f"F{row}", "currency": "EUR", "country_code": "ES"} | extra)
    add(None, None, first, END)
    return add


@pytest.fixture
def ask(client, company):
    def get(path, status=200, **params):
        response = client.get(f"/companies/{company.id}/customers/{path}",
                              params={"currency": "EUR"} | params)
        assert response.status_code == status, response.text
        return response.json()
    return get


# --- Compran menos ---------------------------------------------------------------

NOW, BEFORE = date(2025, 11, 5), date(2024, 11, 5)


@pytest.mark.parametrize("before, now, enters", [
    ("100", "70", True), ("100", "70.01", False),       # Al menos un 30 % menos.
    ("100", "10", True), ("100", "120", False)])
def test_thirty_per_cent_less_than_a_year_ago(sell, ask, before, now, enters):
    sell("ana", "A", BEFORE, amount=before)
    sell("ana", "A", NOW, amount=now)

    page = ask("declining")

    assert [c["customer_ref"] for c in page["items"]] == (["ana"] if enters else [])
    assert page["total"] == int(enters) and page["unavailable_reason"] is None
    if enters:
        (ana,) = page["items"]
        assert (Decimal(ana["net_sales"]), Decimal(ana["previous"]), Decimal(ana["change"])) == (
            Decimal(now), Decimal(before), Decimal(now) - Decimal(before))
        assert Decimal(ana["change_pct"]) == (Decimal(now) - Decimal(before)) * 100 / Decimal(before)
        assert ana["last_purchase"] == "2025-11-05"


def test_the_two_periods_are_three_months_up_to_the_last_day(sell, ask):
    sell("dentro", "A", date(2024, 10, 1), date(2024, 12, 31), amount="50")
    sell("dentro", "A", date(2025, 10, 1), date(2025, 12, 31), amount="5")
    sell("fuera", "A", date(2025, 1, 1), date(2025, 9, 30), amount="500")
    sell("fuera", "A", date(2024, 12, 1), date(2025, 12, 1), amount="10")

    page = ask("declining")

    assert (page["date_from"], page["date_to"], page["previous_from"], page["previous_to"]) == (
        "2025-10-01", "2025-12-31", "2024-10-01", "2024-12-31")
    assert [(c["customer_ref"], Decimal(c["net_sales"]), Decimal(c["previous"]))
            for c in page["items"]] == [("dentro", 10, 100)]


def test_only_those_who_still_buy(sell, ask):
    sell("sin compras", "A", BEFORE, amount="100")
    sell("solo devuelve", "A", BEFORE, amount="100")
    sell("solo devuelve", "A", NOW, amount="-5", kind=LineType.RETURN)
    sell("se pierde", "A", BEFORE, amount="100")            # Cumple D76: está en su lista.
    sell("se pierde", "A", *ago(90, 80, 70))
    sell("nuevo", "A", NOW)                                 # Hace un año no compraba.
    assert ask("declining")["items"] == []
    assert [c["customer_ref"] for c in ask("lapsing")["items"]] == ["se pierde"]


def test_they_go_by_the_money_lost_and_by_any_column(sell, ask):
    for customer, before, now in (("ana", 100, 50), ("beto", 1000, 600), ("carla", 200, 20)):
        sell(customer, "A", BEFORE, amount=before)
        sell(customer, "A", NOW + timedelta(days=now % 7), amount=now)

    def walk(**params):
        seen, cursor = [], {}
        while cursor is not None:
            page = ask("declining", limit=1, **params, **cursor)
            assert page["total"] == 3
            seen += [c["customer_ref"][0] for c in page["items"]]
            cursor = {"cursor": page["next_cursor"]} if page["next_cursor"] else None
        return "".join(seen)
    assert walk() == "bca"                                  # -400, -180 y -50.
    assert walk(order="change", direction="desc") == "acb"
    assert walk(order="change_pct") == "cab"                # -90, -50 y -40 %.
    assert walk(order="customer") == "abc"
    assert walk(order="net_sales") == "bac"
    assert walk(order="previous", direction="asc") == "acb"
    assert walk(order="last_purchase") == "cba"             # El 11, el 10 y el 6 de noviembre.


@pytest.mark.parametrize("first, enough", [(START, True), (START + timedelta(days=1), False)])
def test_without_fifteen_months_it_says_why(sell, ask, enough):
    sell("ana", "A", BEFORE, amount="100")
    sell("ana", "A", NOW, amount="10")
    page = ask("declining")
    assert len(page["items"]) == int(enough)
    assert (page["unavailable_reason"] is None) is enough
    if not enough:
        assert "los datos empiezan el 02/10/2024" in page["unavailable_reason"]


def test_merged_codes_are_one_customer(sell, ask, client, company):
    """Sin unir, parece que «ana» compra menos; con sus dos códigos, compra lo mismo (D118)."""
    sell("ana", "A", BEFORE, amount="100")
    sell("ana", "A", NOW, amount="10")
    sell("ana2", "A", NOW, amount="90")
    assert len(ask("declining")["items"]) == 1
    response = client.post(f"/companies/{company.id}/merges",
                           json={"kind": "customer", "code": "ana2", "main_code": "ana"})
    assert response.status_code == 201, response.text
    assert ask("declining")["items"] == []


# --- Productos que han dejado de pedir ---------------------------------------------

def test_a_product_is_dropped_at_the_rhythm_of_each_customer(sell, ask):
    sell("ana", "A", *ago(111, 101, 81, 41), amount="25.00")    # Cada 20 días; lleva 41.
    sell("ana", "B", *ago(100, 70, 40, 10))
    sell("beto", "A", *ago(300, 200, 100, 90), amount="7")      # Cada 100: aún le toca.
    sell("beto", "B", *ago(5))

    page = ask("dropped-products")

    (row,) = page["items"]
    assert (row["customer_ref"], row["product_ref"], row["product_name"]) == ("ana", "A", "Producto A")
    assert (row["purchase_days"], Decimal(row["usual_interval_days"]), row["days_without"],
            row["last_purchase"], Decimal(row["net_sales"])) == (4, 20, 41, "2025-11-20", 100)
    assert (page["total"], page["last_day"], page["next_cursor"]) == (1, "2025-12-31", None)


@pytest.mark.parametrize("days, enters", [
    ((81, 61, 41), True), ((80, 60, 40), False), ((36, 33, 30), True), ((35, 32, 29), False),
    ((90, 60), False), ((382, 373, 364), True), ((383, 374, 365), False)])
def test_the_limits_are_those_of_the_lost_customers(sell, ask, days, enters):
    sell("ana", "A", *ago(*days))
    sell("ana", "B", *ago(20, 1))
    assert len(ask("dropped-products")["items"]) == int(enters)


def test_only_of_customers_who_have_bought_something_else_since(sell, ask):
    sell("se pierde", "A", *ago(100, 90, 80))
    sell("se pierde", "B", *ago(70))                        # Todo él lleva demasiado sin comprar.
    # Compra cada 100 días: no se está perdiendo, pero tampoco ha vuelto desde entonces.
    sell("no ha vuelto", "B", *ago(400, 300, 200, 41))
    sell("no ha vuelto", "A", *ago(81, 61, 41))
    sell("no ha vuelto", "B", *ago(3), kind=LineType.RETURN, amount="-1")
    sell("ha vuelto", "A", *ago(81, 61, 41))
    sell("ha vuelto", "C", *ago(2))
    assert [(c["customer_ref"], c["product_ref"]) for c in ask("dropped-products")["items"]] == [
        ("ha vuelto", "A")]
    assert [c["customer_ref"] for c in ask("lapsing")["items"]] == ["se pierde"]


def test_one_customer_and_the_pages(sell, ask):
    for customer, amount in (("ana", "10"), ("beto", "30"), ("a/na", "20")):
        for product in ("A", "B"):
            sell(customer, product, *ago(81, 61, 41), amount=amount)
        sell(customer, "C", *ago(2))
    seen, cursor = [], {}
    while cursor is not None:
        page = ask("dropped-products", limit=1, **cursor)
        assert page["total"] == 6
        seen += [(c["customer_ref"], c["product_ref"]) for c in page["items"]]
        cursor = {"cursor": page["next_cursor"]} if page["next_cursor"] else None
    assert seen == [("beto", "A"), ("beto", "B"), ("a/na", "A"), ("a/na", "B"), ("ana", "A"), ("ana", "B")]
    one = ask("dropped-products", customer="a/na", order="name", direction="desc")
    assert [(c["customer_ref"], c["product_ref"]) for c in one["items"]] == [("a/na", "B"), ("a/na", "A")]
    for order in ("customer", "name", "usual_interval", "purchase_days", "last_purchase", "days_without"):
        assert len(ask("dropped-products", order=order)["items"]) == 6


def test_the_place_counts_in_both(sell, ask):
    sell("ana", "A", BEFORE, amount="100", store="Centro")
    sell("ana", "A", NOW, amount="10", store="Centro")
    sell("ana", "A", NOW, amount="500", store="Norte")
    assert ask("declining")["items"] == []
    assert len(ask("declining", store="label:centro")["items"]) == 1
    sell("beto", "A", *ago(81, 61, 41), store="Centro")
    sell("beto", "B", *ago(3), store="Norte")
    assert len(ask("dropped-products")["items"]) == 1
    assert ask("dropped-products", store="label:centro")["items"] == []


def test_a_company_without_sales(ask):
    assert ask("declining")["items"] == [] and ask("dropped-products")["items"] == []
    ask("declining", 422, order="precio")
