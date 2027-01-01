"""Qué pedir y cuánto (D143). Las cuentas, a mano: 90 días de ventas antes de la foto."""

from decimal import Decimal

import pytest

from tests.api.test_stock import shop  # noqa: F401 — la tienda con existencias.

pytestmark = pytest.mark.db

FILE = ("Código;Cantidad;Coste\n"
        "A;10;2\n"          # 1 al día, le quedan 10: no llega a 14 + 7.
        "B;21;\n"           # 1 al día, le quedan 21: justo el límite, se pide.
        "C;22;1\n"          # 1 al día, le quedan 22: llega.
        "D;0;3\n"           # Agotado, 2 al día.
        "E;5;1\n")          # Sin ventas: nada que pedir.


@pytest.fixture
def orders(shop):  # noqa: F811
    for day in ("2026-04-01", "2026-06-29"):
        shop.sale("A", day, "45", supplier="Norte")
        shop.sale("B", day, "45", supplier=" norte ")
        shop.sale("C", day, "45", supplier="Sur")
        shop.sale("D", day, "90")
    assert shop.upload(FILE).status_code == 201

    def get(**params):
        response = shop.client.get(shop.url + "/orders", params=params)
        assert response.status_code == 200, response.text
        return response.json()

    get.shop = shop
    return get


def test_what_to_order_and_how_much(orders):
    plan = orders()

    # A: 1 × (14 + 7 + 30) − 10 = 41. B: 51 − 21 = 30. D: 2 × 51 = 102, agotado.
    assert [(i["product_ref"], i["order"], i["sold_out"]) for i in plan["items"]] == [
        ("D", 102, True), ("A", 41, False), ("B", 30, False)]
    a = plan["items"][1]
    assert (Decimal(a["daily_units"]), Decimal(a["days_left"]), Decimal(a["cost"])) == (1, 10, 82)
    norte, sin, sur = plan["suppliers"]
    assert (norte["products"], norte["units"], norte["without_cost"]) == (2, 71, 1)
    assert {k: Decimal(v) for k, v in norte["cost"].items()} == {"EUR": 82}
    assert (sin["name"], sin["products"]) == (None, 1)
    assert (sur["products"], sur["lead_days"], sur["own_lead"]) == (0, 14, False)


def test_the_lead_time_of_a_supplier_changes_what_to_order(orders):
    key = next(s["key"] for s in orders()["suppliers"] if s["products"] == 2)
    put = orders.shop.client.put
    url = orders.shop.url + "/orders/lead-time"

    assert put(url, json={"supplier": key, "days": 2}).status_code == 204
    plan = orders()
    # Con 2 + 7 = 9 días, A (10) y B (21) llegan.
    assert [i["product_ref"] for i in plan["items"]] == ["D"]
    assert next(s for s in plan["suppliers"] if s["key"] == key)["own_lead"] is True

    assert put(url, json={"supplier": key, "days": None}).status_code == 204
    assert len(orders()["items"]) == 3
    assert put(url, json={"supplier": key, "days": 0}).status_code == 422
    assert put(url, json={"supplier": "Norte", "days": 3}).status_code == 422


def test_the_margin_and_the_days_to_cover_can_be_chosen(orders):
    plan = orders(safety_days=0, cover_days=10)
    # 14 días de límite: A, 24 − 10 = 14; D, 2 × 24 = 48; B (21) llega.
    assert [(i["product_ref"], i["order"]) for i in plan["items"]] == [("D", 48), ("A", 14)]


def test_it_downloads_one_supplier(orders):
    key = next(s["key"] for s in orders()["suppliers"] if s["products"] == 2)
    response = orders.shop.client.get(orders.shop.url + "/orders/export",
                                      params={"format": "csv", "supplier": key})
    assert response.status_code == 200
    rows = response.content.decode("utf-8-sig").splitlines()
    assert len(rows) == 3 and ";A;" in rows[1] and ";41;" in rows[1]


def test_without_a_snapshot_there_is_nothing_to_order(shop):  # noqa: F811
    plan = shop.client.get(shop.url + "/orders").json()
    assert (plan["snapshot_date"], plan["items"]) == (None, [])
