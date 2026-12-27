"""Por qué han cambiado las ventas (IMPROVEMENTS.md, mejora 44; D108). Contado a mano."""

from datetime import date
from decimal import Decimal

import pytest

from app.services.imports.canonical import LineType
from tests.api.test_cohorts import company, sell  # noqa: F401  (fixtures)

pytestmark = pytest.mark.db

BEFORE, NOW = date(2025, 1, 1), date(2025, 2, 10)


@pytest.fixture
def why(client, company):  # noqa: F811
    def get(**params):
        query = {"date_from": "2025-02-01", "date_to": "2025-02-28", "compare": "custom",
                 "compare_from": "2025-01-01", "compare_to": "2025-01-31"} | params
        response = client.get(f"/companies/{company.id}/indicators/why", params=query)
        assert response.status_code == 200, response.text
        return response.json()
    return get


@pytest.fixture
def order(sell):  # noqa: F811
    """Un pedido de una línea (o varias con el mismo número)."""
    def add(number, day, amount, **extra):
        sell([f"c{number}"], day, amount=Decimal(amount), document_id=number, **extra)
    return add


def split(block):
    s = block["split"]
    return s and (s["orders"], s["average_order"], s["outside_orders"])


def listed(breakdown):
    return ([(i["name"], i["change"]) for i in breakdown["up"]],
            [(i["name"], i["change"]) for i in breakdown["down"]], breakdown["rest"])


def test_the_change_is_shared_between_orders_and_average_order(order, why):
    for n in range(4):                      # Antes: 4 pedidos de 100.
        order(f"a{n}", BEFORE, "100.00")
    for n in range(3):                      # Ahora: 3 pedidos de 90.
        order(f"b{n}", NOW, "90.00")

    body = why()

    block = body["by_currency"][0]
    assert (block["current"]["net_sales"], block["previous"]["net_sales"], block["change"]) == (
        "270.00", "400.00", "-130.00")
    # Pedidos: −1 × (90 + 100) / 2 = −95. Importe medio: −10 × (3 + 4) / 2 = −35.
    assert split(block) == ("-95.00", "-35.00", "0.00")
    assert body["length_warning"] and "28 días frente a 31" in body["length_warning"]
    assert set(body["definitions"]) == {"split", "orders", "other", "lists"}


def test_returns_outside_an_order_are_a_third_reason(order, sell, why):  # noqa: F811
    order("a1", BEFORE, "100.00")
    order("b1", NOW, "100.00")
    order("b2", NOW, "100.00")
    sell(["c"], NOW, kind=LineType.RETURN, amount=Decimal("-30.00"), document_id="R1")
    # Una devolución dentro de un pedido sí es del pedido.
    sell(["c"], NOW, kind=LineType.RETURN, amount=Decimal("-10.00"), document_id="b2")

    block = why()["by_currency"][0]

    assert block["change"] == "60.00"
    # Pedidos: +1 × (95 + 100) / 2 = 97,50. Importe medio: −5 × 1,5 = −7,50. Sueltas: −30.
    assert split(block) == ("97.50", "-7.50", "-30.00")
    assert block["current"]["average_order"] == "95.00"


def test_the_parts_always_add_up_to_the_cent(order, why):
    for n in range(3):
        order(f"a{n}", BEFORE, "33.33" if n else "33.34")
    for n in range(7):
        order(f"b{n}", NOW, "10.01" if n else "10.00")
    block = why()["by_currency"][0]
    assert sum(Decimal(v) for v in split(block)) == Decimal(block["change"]) == Decimal("-29.94")


@pytest.mark.parametrize("day, message", [(BEFORE, "el periodo elegido"),
                                          (NOW, "con el que se compara")])
def test_without_orders_in_one_period_it_is_not_shared(sell, order, why, day, message):  # noqa: F811
    sell(["x"], BEFORE, kind=LineType.RETURN, amount=Decimal("-1.00"))
    order("a1", day, "50.00")
    sell(["x"], date(2025, 2, 27), kind=LineType.RETURN, amount=Decimal("-1.00"))
    block = why()["by_currency"][0]
    assert block["split"] is None
    assert message in block["split_reason"]
    assert block["products"]["rest"] == block["change"]


def test_a_sale_without_document_stops_the_split(order, sell, why):  # noqa: F811
    order("a1", BEFORE, "50.00")
    sell(["x"], NOW, document_id=None)
    block = why()["by_currency"][0]
    assert block["split"] is None and "número de documento" in block["split_reason"]
    assert block["current"]["orders"] is None


def test_each_list_adds_up_with_the_rest(order, sell, why):  # noqa: F811
    for n in range(7):                      # Siete productos que suben 1, 2, … 7.
        order(f"b{n}", NOW, f"{n + 1}.00", product_ref=f"P{n}", product_name=f"Cosa {n}",
              store="Centro", product_category="Casa")
    order("a1", BEFORE, "100.00", product_ref="V", product_name="Vieja", store="centro ",
          country_code="FR")
    sell(["x"], NOW, kind=LineType.DISCOUNT, amount=Decimal("-3.00"), product_ref="D",
         product_name="Descuento", store="Centro", product_category="Casa")

    block = why()["by_currency"][0]

    assert block["change"] == "-75.00"
    up, down, rest = listed(block["products"])
    assert up == [("Cosa 6", "7.00"), ("Cosa 5", "6.00"), ("Cosa 4", "5.00"),
                  ("Cosa 3", "4.00"), ("Cosa 2", "3.00")]
    assert down == [("Vieja", "-100.00")]
    assert rest == "0.00"                   # 1 + 2 de los otros productos − 3 de descuento.
    # La tienda junta mayúsculas y espacios: 28 − 3 − 100.
    assert listed(block["stores"]) == ([], [("Centro", "-75.00")], "0.00")
    assert listed(block["categories"]) == (
        [("Casa", "28.00")], [(None, "-100.00")], "-3.00")
    countries = block["countries"]
    assert [(i["country_code"], i["change"]) for i in countries["up"] + countries["down"]] == [
        ("ES", "25.00"), ("FR", "-100.00")]


def test_lists_without_data_are_left_out(order, why):
    order("a1", BEFORE, "50.00", country_code=None)
    order("b1", NOW, "60.00", country_code=None)
    block = why()["by_currency"][0]
    assert (block["categories"], block["stores"], block["countries"]) == (None, None, None)


def test_the_place_filter_and_no_comparison(order, why):
    order("a1", BEFORE, "50.00")
    order("b1", NOW, "60.00", country_code="FR")
    order("b2", NOW, "10.00")
    assert why(country="FR")["by_currency"][0]["change"] == "60.00"
    body = why(compare_from="2024-01-01", compare_to="2024-01-31")
    assert body["by_currency"] == [] and "no cubren entero" in body["reason"]


def test_currencies_are_never_mixed(order, why):
    order("a1", BEFORE, "50.00")
    order("b1", NOW, "60.00", currency="GBP")
    changes = {b["currency"]: b["change"] for b in why()["by_currency"]}
    assert changes == {"EUR": "-50.00", "GBP": "60.00"}
