"""Informes a medida (D99): cifras calculadas a mano y cruzadas con las del panel."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

PERIOD = {"date_from": "2026-01-01", "date_to": "2026-02-28"}


def at(month, day):
    return datetime(2026, month, day, 12, tzinfo=timezone.utc)


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    lines = [
        # Enero: pedido 1 (A 100 con coste 60 y B 50) y pedido 2 (A 30), y un vale de -10.
        dict(transaction_date=at(1, 10), document_id="1", product_ref="A", product_name="Alfa",
             product_category="Cocina", quantity=2, amount=100, cost_amount=60, customer_ref="C1",
             store="Centro", supplier="Norte", tax_amount=21, country_code="ES"),
        dict(transaction_date=at(1, 10), document_id="1", product_ref="B", product_name="Beta",
             quantity=1, amount=50, customer_ref="C1", store="Centro", country_code="ES"),
        dict(transaction_date=at(1, 20), document_id="2", product_ref="A", product_name="Alfa",
             product_category="Cocina", quantity=1, amount=30, cost_amount=20, country_code="FR"),
        dict(transaction_date=at(1, 20), document_id="2", line_type=LineType.DISCOUNT, amount=-10,
             country_code="FR"),
        # Febrero: pedido 3 (B 200) y una devolución de A (-30).
        dict(transaction_date=at(2, 5), document_id="3", product_ref="B", product_name="Beta",
             quantity=4, amount=200, customer_ref="C2", store="Norte", country_code="ES"),
        dict(transaction_date=at(2, 6), document_id="4", line_type=LineType.RETURN, product_ref="A",
             product_name="Alfa", product_category="Cocina", quantity=-1, amount=-30,
             cost_amount=-20, customer_ref="C1", store="Centro", country_code="ES"),
        # En libras: va aparte.
        dict(transaction_date=at(2, 7), document_id="5", product_ref="A", quantity=1, amount=7,
             currency="GBP"),
        # Un envío: no son ventas netas.
        dict(transaction_date=at(2, 7), document_id="5", line_type=LineType.SHIPPING, amount=5,
             currency="GBP"),
    ]
    for row, line in enumerate(lines, start=2):
        make_line(batch, row, **{"currency": "EUR"} | line)
    db.commit()
    return company


def run(client, company, **params):
    return client.get(f"/companies/{company.id}/reports/run", params=PERIOD | params)


def block(response, currency="EUR"):
    assert response.status_code == 200, response.text
    return next(b for b in response.json()["by_currency"] if b["currency"] == currency)


def table(response, currency="EUR"):
    """{(etiquetas de grupo): {cifra: valor como Decimal o texto}}."""
    return {tuple(c["label"] for c in row["groups"]): row["values"]
            for row in block(response, currency)["rows"]}


def money(value):
    return None if value is None else Decimal(value)


def test_sales_by_month_match_the_panel(client, company):
    response = run(client, company, group=["month"],
                   figure=["net_sales", "orders", "units", "average_order_value"])
    rows = table(response)
    # Enero: 100+50+30-10 = 170; febrero: 200-30 = 170.
    assert [money(r["net_sales"]) for r in rows.values()] == [170, 170]
    assert [r["orders"] for r in rows.values()] == ["2", "1"]      # La devolución no es un pedido.
    assert [money(r["units"]) for r in rows.values()] == [4, 3]
    total = block(response)["total"]
    assert (money(total["net_sales"]), total["orders"], money(total["units"]),
            money(total["average_order_value"])) == (340, "3", 7, Decimal("113.33"))
    assert money(block(response, "GBP")["total"]["net_sales"]) == 7

    panel = client.get(f"/companies/{company.id}/indicators", params=PERIOD).json()
    eur = panel["current"]["by_currency"][0]
    assert money(eur["net_sales"]["value"]) == money(total["net_sales"])
    assert str(eur["orders"]["value"]) == total["orders"]
    assert money(eur["units"]["value"]) == money(total["units"])
    assert money(eur["average_order_value"]["value"]) == money(total["average_order_value"])


def test_products_keep_discounts_apart_and_add_up_to_the_panel(client, company):
    response = run(client, company, group=["product"], figure=["net_sales", "margin", "costed_net"])
    rows = table(response)
    assert {k[0]: money(v["net_sales"]) for k, v in rows.items()} == {
        "Beta": 250, "Alfa": 100, "Descuentos": -10}
    # Alfa: ventas con coste 130-30 = 100, coste 60+20-20 = 60.
    assert money(rows[("Alfa",)]["margin"]) == 40
    assert rows[("Beta",)]["margin"] is None                    # Sin coste, sin margen.
    assert money(block(response)["total"]["net_sales"]) == 340
    # Solo 100 de 340 traen coste: menos de la mitad, sin margen en el total (D79).
    assert block(response)["total"]["margin"] is None


def test_missing_data_is_always_in_sight(client, company):
    rows = table(run(client, company, group=["supplier"], figure=["net_sales"]))
    assert {k[0]: money(v["net_sales"]) for k, v in rows.items()} == {
        "Norte": 100, "Sin proveedor": 240}
    rows = table(run(client, company, group=["category"], figure=["net_sales"]))
    assert {k[0]: money(v["net_sales"]) for k, v in rows.items()} == {
        "Cocina": 100, "Sin categoría": 250, "Descuentos": -10}


def test_two_groupings_filters_and_taxes(client, company):
    rows = table(run(client, company, group=["store", "month"], figure=["net_sales"]))
    assert money(rows[("Centro", "enero de 2026")]["net_sales"]) == 150
    assert money(rows[("Centro", "febrero de 2026")]["net_sales"]) == -30
    assert money(rows[("Norte", "febrero de 2026")]["net_sales"]) == 200
    assert money(rows[("Sin tienda", "enero de 2026")]["net_sales"]) == 20

    rows = table(run(client, company, group=["month"], figure=["tax_base", "tax", "untaxed"]))
    january = rows[("enero de 2026",)]
    assert (money(january["tax_base"]), money(january["tax"]), money(january["untaxed"])) == (100, 21, 70)

    only_france = run(client, company, group=["month"], figure=["net_sales"], country="FR")
    assert money(block(only_france)["total"]["net_sales"]) == 20


def test_what_cannot_be_added_is_computed_apart(client, company):
    response = run(client, company, group=["store"], figure=["orders", "customers", "last_sale"])
    total = block(response)["total"]
    # C1 compra en Centro y C2 en Norte: dos clientes, tres pedidos.
    assert (total["orders"], total["customers"], total["last_sale"]) == ("3", "2", "2026-02-05")


def test_sorting_limit_and_pages(client, company):
    response = run(client, company, group=["product"], figure=["net_sales"], sort="net_sales",
                   direction="asc", rows=2)
    eur = block(response)
    assert [r["groups"][0]["label"] for r in eur["rows"]] == ["Descuentos", "Alfa"]
    assert (eur["total_rows"], eur["shown_rows"]) == (3, 2)
    assert money(eur["total"]["net_sales"]) == 340              # El total es de todas.

    second = block(run(client, company, group=["product"], figure=["net_sales"], offset=2))
    assert [r["groups"][0]["label"] for r in second["rows"]] == ["Descuentos"]


def test_a_chart_only_when_the_first_grouping_is_time(client, company):
    eur = block(run(client, company, group=["month"], figure=["net_sales"]))
    assert eur["chart"]["figure"] == "net_sales"
    assert [(p["start"], money(p["value"])) for p in eur["chart"]["points"]] == [
        ("2026-01-01", 170), ("2026-02-01", 170)]
    assert block(run(client, company, group=["store", "month"], figure=["net_sales"]))["chart"] is None
    quarters = table(run(client, company, group=["quarter"], figure=["net_sales"]))
    assert list(quarters) == [("T1 2026",)]


@pytest.mark.parametrize("params,reason", [
    ({"group": ["day", "month"], "figure": ["net_sales"]}, "dos agrupaciones de tiempo"),
    ({"group": ["store", "store"], "figure": ["net_sales"]}, "dos veces"),
    ({"group": ["product"], "figure": ["average_order_value"]}, "Importe medio"),
    ({"group": ["customer"], "figure": ["customers"]}, "Clientes"),
    ({"group": ["product"], "figure": ["products"]}, "Productos"),
    ({"group": ["category"], "figure": ["discounts"]}, "Descuentos"),
    ({"group": ["month"], "figure": ["amount; DROP TABLE"]}, "no existe"),
    ({"group": ["transaction_date"], "figure": ["net_sales"]}, "no existe"),
    ({"group": ["month"], "figure": ["net_sales"], "sort": "orders"}, "ordenar"),
    ({"group": ["month", "store", "brand"], "figure": ["net_sales"]}, "una o dos"),
])
def test_nonsense_is_rejected_saying_why(client, company, params, reason):
    response = run(client, company, **params)
    assert response.status_code == 422, response.text
    assert reason in response.json()["detail"]


def test_without_costs_there_is_no_margin(client, db, dev_user, make_company, join, make_batch,
                                          make_line):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    db.commit()
    response = run(client, company, group=["month"], figure=["margin"])
    assert response.status_code == 422
    assert "coste" in response.json()["detail"]
    catalog = client.get(f"/companies/{company.id}/reports/catalog").json()
    assert "margin" not in [f["id"] for f in catalog["figures"]]
    assert all("margin" not in t["figures"] for t in catalog["templates"])


def test_the_catalog_opens_with_ready_made_reports_that_work(client, company):
    catalog = client.get(f"/companies/{company.id}/reports/catalog").json()
    assert 6 <= len(catalog["templates"]) <= 8
    for template in catalog["templates"]:
        response = run(client, company, group=template["groups"], figure=template["figures"],
                       sort=template["sort"], direction=template["direction"])
        assert response.status_code == 200, (template["id"], response.text)


@pytest.mark.parametrize("fmt", ["csv", "xlsx"])
def test_the_file_has_every_row_and_the_total(client, company, fmt):
    response = client.get(f"/companies/{company.id}/reports/export", params=PERIOD | {
        "group": ["product"], "figure": ["net_sales"], "format": fmt})
    assert response.status_code == 200, response.text
    assert "attachment" in response.headers["content-disposition"]
    if fmt == "csv":
        text = response.content.decode("utf-8-sig")
        assert "Producto;Código;Ventas netas;Moneda" in text
        assert "Beta;B;250,00;EUR" in text and "Total;;340,00;EUR" in text and ";7,00;GBP" in text


def test_a_reader_sees_reports_but_cannot_download_them(client, db, dev_user, make_company, join):
    company = make_company()
    join(dev_user, company, Role.READER)
    db.commit()
    assert run(client, company, group=["month"], figure=["net_sales"]).status_code == 200
    response = client.get(f"/companies/{company.id}/reports/export",
                          params=PERIOD | {"group": "month", "figure": "net_sales"})
    assert response.status_code == 403


# --- Guardar (mismas reglas que las vistas, D103) ------------------------------------------

REPORT = {"name": "Ventas por tienda", "screen": "report",
          "params": {"agrupar": "store,month", "columnas": "net_sales,orders", "periodo": "last12m",
                     "orden": "net_sales.desc", "filas": "100"}}


def views(company):
    return f"/companies/{company.id}/saved-views"


def test_a_report_is_saved_changed_and_recorded(client, company):
    created = client.post(views(company), json=REPORT | {"shared": True})
    assert created.status_code == 201, created.text
    changed = client.patch(f"{views(company)}/{created.json()['id']}", json={
        "params": REPORT["params"] | {"columnas": "net_sales"}})
    assert changed.status_code == 200, changed.text
    assert changed.json()["params"]["columnas"] == "net_sales"
    entries = client.get(f"/companies/{company.id}/activity").json()["items"]
    assert [(e["action"], e["detail"]) for e in entries][:2] == [
        ("view.changed", "report"), ("view.shared", "report")]


@pytest.mark.parametrize("change", [
    {"agrupar": "day,month"}, {"columnas": "password"}, {"agrupar": "product", "columnas": "products"},
    {"filas": "999999"}, {"orden": "brand.asc"}])
def test_a_saved_report_is_checked_like_a_run(client, company, change):
    response = client.post(views(company), json=REPORT | {"params": REPORT["params"] | change})
    assert response.status_code == 422, response.text


def test_reports_have_their_own_limit(client, company, monkeypatch):
    monkeypatch.setattr("app.services.saved_views.MAX_PER_PERSON", 1)
    assert client.post(views(company), json=REPORT).status_code == 201
    assert client.post(views(company), json={"name": "Vista", "screen": "panel"}).status_code == 201
    again = client.post(views(company), json=REPORT)
    assert again.status_code == 409 and "informes" in again.json()["detail"]
