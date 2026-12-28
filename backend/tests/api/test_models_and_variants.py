"""Modelos, tallas y colores (D124). Los casos se calculan a mano."""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role, StockItem, StockSnapshot
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

PERIOD = {"date_from": "2025-01-01", "date_to": "2025-01-31"}


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.OWNER)
    return company


@pytest.fixture
def add(company, make_batch, make_line):
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def line(ref, amount, model=None, size=None, color=None, *, units=1, month=1,
             kind=LineType.SALE, **extra):
        row = next(rows)
        make_line(batch, row=row, line_type=kind, amount=Decimal(amount), product_ref=ref,
                  document_id=f"F{row}", quantity=None if units is None else Decimal(units),
                  product_model=model, product_size=size, product_color=color,
                  transaction_date=datetime(2025, month, 15, 12, tzinfo=timezone.utc),
                  **{"currency": "EUR"} | extra)
    return line


@pytest.fixture
def stock(db, company, dev_user):
    def save(**quantities):
        snapshot = StockSnapshot(company_id=company.id, created_by=dev_user.id, currency="EUR",
                                 snapshot_date=date(2025, 2, 1), filename="foto.csv", reading={})
        db.add(snapshot)
        db.flush()
        for ref, quantity in quantities.items():
            for number, part in enumerate(quantity if isinstance(quantity, list) else [quantity]):
                store = f"Tienda {number}"
                db.add(StockItem(snapshot_id=snapshot.id, company_id=company.id, product_ref=ref,
                                 store=store, store_key=f"label:{store.lower()}",
                                 quantity=Decimal(part)))
        db.flush()
    return save


@pytest.fixture
def ask(client, company):
    def get(path="", **params):
        response = client.get(f"/companies/{company.id}/models{path}", params=PERIOD | params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


@pytest.fixture
def detail(ask):
    return lambda model="label:camiseta", **params: ask("/detail", model=model, currency="EUR",
                                                        **params)


def rows(found):
    return [(v["size"], v["color"], Decimal(v["net_sales"]), v["units"] and Decimal(v["units"]),
             v["stock"] and Decimal(v["stock"])) for v in found["variants"]]


def test_a_model_adds_up_its_sizes_and_colors(add, ask):
    add("C-M", "10", "Camiseta", "M", "Rojo")
    add("C-L", "30", "camiseta ", "L", "Rojo", units=3)
    add("C-L", "-10", "Camiseta", "L", "Rojo", units=-1, kind=LineType.RETURN)
    add("T", "70")
    add(None, "-5", kind=LineType.DISCOUNT, units=None)
    block, = ask()["by_currency"]

    assert (Decimal(block["net_sales"]), Decimal(block["discounts"])) == (100, -5)
    assert [(m["key"], m["model"], m["products"], Decimal(m["net_sales"]), Decimal(m["units"]),
             Decimal(m["share_pct"])) for m in block["models"]] == [
        ("none", None, 1, 70, 1, 70), ("label:camiseta", "Camiseta", 2, 30, 3, 30)]


def test_the_models_can_be_compared_with_another_period(add, ask):
    add("C-M", "10", "Camiseta")
    add("P", "40", "Pantalón", month=2)
    found = ask(date_from="2025-02-01", date_to="2025-02-28", compare="previous")
    block, = found["by_currency"]
    if found["comparison"]["date_from"]:
        assert [(m["model"], Decimal(m["compared"]["change"])) for m in block["models"]] == [
            ("Pantalón", 40), ("Camiseta", -10)]
    else:
        assert found["comparison"]["unavailable_reason"]


def test_opening_a_model_shows_each_size_and_color(add, detail):
    add("C-MR", "10", "Camiseta", "M", "Rojo")
    add("C-MR2", "5", "Camiseta", "m", "ROJO")          # Otro código de la misma talla y color.
    add("C-MR", "1", "Camiseta", "M", "Rojo")
    add("C-MA", "64", "Camiseta", "M", "Azul", units=2)
    add("C-X", "20", "Camiseta")
    add("P", "999", "Pantalón", "M", "Rojo")
    found = detail()

    assert (found["model"], Decimal(found["net_sales"]), Decimal(found["units"])) == ("Camiseta", 100, 6)
    assert rows(found) == [("M", "Azul", 64, 2, None), (None, None, 20, 1, None),
                           ("M", "Rojo", 16, 3, None)]
    assert found["variants"][2]["products"] == 2
    assert (found["stock_date"], found["stock"]) == (None, None)


def test_the_stock_is_that_of_the_codes_of_each_size(add, detail, stock):
    add("C-M", "10", "Camiseta", "M")
    add("C-L", "30", "Camiseta", "L")
    add("C-S", "8", "Camiseta", "S", month=3)           # Ahora no se vende, pero queda.
    add("C-XL", "8", "Camiseta", "XL", month=3)         # Ni se vende ni queda.
    stock(**{"C-M": [2, 3], "C-S": 7, "C-XL": 0, "OTRO": 50})
    found = detail()

    assert found["stock_date"] == "2025-02-01"
    assert Decimal(found["stock"]) == 12
    assert rows(found) == [("L", None, 30, 1, None), ("M", None, 10, 1, 5), ("S", None, 0, 0, 7)]
    assert Decimal(detail(store="label:tienda 1")["stock"]) == 3


def test_a_code_shared_by_several_sizes_only_counts_in_the_total(add, detail, stock):
    add("C", "10", "Camiseta", "M")
    add("C", "30", "Camiseta", "L")
    add("C-S", "5", "Camiseta", "S")
    stock(**{"C": 9, "C-S": 1})
    found = detail()

    assert Decimal(found["stock"]) == 10
    assert rows(found) == [("L", None, 30, 1, None), ("M", None, 10, 1, None), ("S", None, 5, 1, 1)]


def test_a_code_of_several_models_belongs_to_none(add, detail, stock):
    add("X", "10", "Camiseta", "M")
    add("X", "10", "Pantalón", "M")
    stock(X=9)
    found = detail()
    assert (found["stock"], rows(found)) == (None, [("M", None, 10, 1, None)])


def test_a_code_without_model_in_some_sales_is_still_of_its_model(add, detail, stock):
    add("X", "10", "Camiseta", "M")
    add("X", "10")
    stock(X=9)
    assert rows(detail()) == [("M", None, 10, 1, 9)]


@pytest.mark.parametrize("model", ["none", "camiseta", "label:"])
def test_a_wrong_model_is_rejected(client, company, add, model):
    add("X", "10", "Camiseta")
    response = client.get(f"/companies/{company.id}/models/detail",
                          params=PERIOD | {"currency": "EUR", "model": model})
    assert response.status_code == 422


def test_the_models_can_be_downloaded(client, company, add):
    add("C-M", "10", "Camiseta", "M")
    add("T", "70")
    response = client.get(f"/companies/{company.id}/models/export",
                          params=PERIOD | {"currency": "EUR", "format": "csv"})
    lines = response.content.decode("utf-8-sig").splitlines()
    assert lines[0].startswith("Modelo;Productos;Unidades;Ventas netas;")
    assert [line.split(";")[0] for line in lines[1:]] == ["Sin modelo", "Camiseta"]
