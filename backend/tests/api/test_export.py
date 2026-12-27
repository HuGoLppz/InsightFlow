"""Exportar las tablas de los análisis a CSV y Excel (IMPROVEMENTS.md, mejora 1; D72)."""

import csv
import io
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from app.models import BatchStatus, Role

pytestmark = pytest.mark.db

MARCH = {"date_from": "2026-03-01", "date_to": "2026-03-31", "currency": "EUR"}
TABLES = ["products", "categories", "countries", "regions", "segments/customers"]


@pytest.fixture
def company(db, make_company, make_batch, make_line):
    company = make_company("Tienda Centro")
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = [("10.00", "ES", "Madrid", "A", "=1+1", "Hogar", "C1", "EUR"),
            ("20.50", "ES", "Sevilla", "B", "Taza", None, "C2", "EUR"),
            ("40.00", "FR", None, "A", "=1+1", "Hogar", "C1", "EUR"),
            ("99.00", "GB", None, "Z", "Libro", None, "C9", "GBP")]
    for row, (amount, code, region, ref, name, category, customer, currency) in enumerate(rows, start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, 10, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), document_id=f"F-{row}", customer_ref=customer,
                  product_ref=ref, product_name=name, product_category=category,
                  quantity=Decimal(1), currency=currency, country_code=code, region=region)
    return company


@pytest.fixture
def analyst(dev_user, company, join):
    join(dev_user, company, Role.ANALYST)
    return company


def get(client, company, table, **params):
    return client.get(f"/companies/{company.id}/{table}/export", params=MARCH | params)


def rows(response) -> list[list[str]]:
    assert response.status_code == 200, response.text
    return list(csv.reader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";"))


def test_products(client, analyst):
    assert rows(get(client, analyst, "products")) == [
        ["Código", "Producto", "Unidades", "Ventas netas", "Moneda"],
        ["A", "'=1+1", "2", "50,00", "EUR"],
        ["B", "Taza", "1", "20,50", "EUR"]]


def test_categories(client, analyst):
    assert rows(get(client, analyst, "categories")) == [
        ["Categoría", "Productos", "Unidades", "Ventas netas", "Peso (%)", "Moneda"],
        ["Hogar", "1", "2", "50,00", "70,9", "EUR"],
        ["Sin categoría", "1", "1", "20,50", "29,1", "EUR"]]


def test_countries(client, analyst):
    assert rows(get(client, analyst, "countries")) == [
        ["País", "Código ISO", "Ventas netas", "Peso (%)", "Pedidos", "Clientes", "Moneda"],
        ["Francia", "FR", "40,00", "56,7", "1", "1", "EUR"],
        ["España", "ES", "30,50", "43,3", "2", "2", "EUR"]]


def test_regions(client, analyst):
    assert [r[:4] for r in rows(get(client, analyst, "regions"))] == [
        ["Región", "País", "Código ISO", "Ventas netas"],
        ["Sin región", "Francia", "FR", "40,00"],
        ["Sevilla", "España", "ES", "20,50"],
        ["Madrid", "España", "ES", "10,00"]]


def test_customers_in_the_chosen_order(client, analyst):
    header, *customers = rows(get(client, analyst, "segments/customers", order="customer"))

    assert header == ["Cliente", "Última compra", "Días desde la última compra", "Pedidos",
                      "Ventas netas", "R", "F", "M", "Segmento", "Moneda"]
    assert [(c[0], c[1], c[3], c[4], c[8]) for c in customers] == [
        ("C1", "2026-03-10", "2", "50,00", ""), ("C2", "2026-03-10", "1", "20,50", "")]


def test_the_place_filter_applies(client, analyst):
    exported = rows(get(client, analyst, "products", country="ES", region="label:madrid"))

    assert [r[3] for r in exported[1:]] == ["10,00"]


def test_every_row_is_exported_not_only_one_page(client, db, analyst, make_batch, make_line):
    batch = make_batch(analyst, content=b"muchos")
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for n in range(520):        # La lista admite 500 por página.
        make_line(batch, row=n + 2, amount=Decimal("1.00"), currency="EUR", quantity=Decimal(1),
                  transaction_date=datetime(2026, 3, 11, 12, tzinfo=timezone.utc),
                  product_ref=f"P{n}", document_id=f"D{n}")

    exported = rows(get(client, analyst, "products"))
    summary = client.get(f"/companies/{analyst.id}/products/summary", params=MARCH).json()

    assert len(exported) - 1 == 522
    total = sum(Decimal(r[3].replace(",", ".")) for r in exported[1:])
    assert total == Decimal(summary["by_currency"][0]["net_sales"])


def test_excel_with_its_information(client, analyst):
    response = get(client, analyst, "products", format="xlsx", country="ES")

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert response.headers["content-disposition"] == (
        'attachment; filename="tienda-centro_productos_eur_2026-03-01_2026-03-31_es.xlsx"')
    assert response.headers["cache-control"] == "no-store"
    book = load_workbook(io.BytesIO(response.content))
    assert [c.value for c in book["Datos"][2]][:4] == ["B", "Taza", 1, 20.5]
    info = {row[0].value: row[1].value for row in book["Información"]}
    assert info["Empresa"] == "Tienda Centro"
    assert info["Periodo"] == "Del 01/03/2026 al 31/03/2026"
    assert info["Lugar"] == "España"
    assert info["Moneda"] == "EUR"


def test_the_file_says_the_store_the_channel_and_the_seller_it_is_limited_to(client, analyst):
    # D80. Ninguna línea tiene tienda: con «Sin tienda» salen todas y con una, ninguna.
    everything = rows(get(client, analyst, "products"))
    assert rows(get(client, analyst, "products", store="none")) == everything
    assert len(rows(get(client, analyst, "products", store="label:centro"))) == 1

    response = get(client, analyst, "products", format="xlsx", store="none",
                   channel="label:tienda online")
    assert "_2026-03-31_sin-tienda_tienda-online.xlsx" in response.headers["content-disposition"]
    book = load_workbook(io.BytesIO(response.content))
    info = {row[0].value: row[1].value for row in book["Información"]}
    assert (info["Lugar"], info["Tienda"], info["Canal"]) == (
        "Todos los países", "Sin tienda", "tienda online")
    assert "Vendedor" not in info


@pytest.mark.parametrize("table", TABLES)
def test_a_reader_cannot_export(client, dev_user, company, join, table):
    join(dev_user, company, Role.READER)

    response = get(client, company, table)

    assert response.status_code == 403
    assert "no permite exportar" in response.json()["detail"]


@pytest.mark.parametrize("table", TABLES)
def test_wrong_requests_are_explained(client, analyst, table):
    backwards = get(client, analyst, table, date_from="2026-04-01")
    pdf = get(client, analyst, table, format="pdf")

    assert backwards.status_code == pdf.status_code == 422
    assert "Formato" in str(pdf.json()["detail"])


@pytest.mark.parametrize("table", TABLES)
def test_a_currency_without_sales_gives_only_the_header(client, analyst, table):
    assert len(rows(get(client, analyst, table, currency="USD"))) == 1
