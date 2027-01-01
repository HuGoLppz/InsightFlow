"""Existencias (D102). Los importes y los días esperados están calculados a mano.

Foto del 30/06/2026: los 90 días anteriores van del 01/04 al 29/06.
"""

import io
import json
import zipfile
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from openpyxl import Workbook
from sqlalchemy import select

from app.models import ActivityLog, BatchStatus, CompanyMembership, Role, StockSnapshot
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

COLUMNS = {"product_ref": "Código", "quantity": "Cantidad", "unit_cost": "Coste"}
FILE = ("Código;Cantidad;Coste\n"
        "A;20;\n"
        "A;20;\n"
        "B;5;4,00\n"
        "D;10;1,5\n"
        "E;-3;2\n"
        "F;7;\n"
        "G;abc;1\n")


@pytest.fixture
def shop(db, client, dev_user, make_company, join, make_batch, make_line):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    db.commit()

    class Shop:
        url = f"/companies/{company.id}/stock"
        row = 1

        def sale(self, ref, day, quantity, cost=None, kind=LineType.SALE, **more):
            self.row += 1
            make_line(batch, row=self.row, product_ref=ref, quantity=Decimal(quantity),
                      transaction_date=datetime.fromisoformat(f"{day}T12:00:00+00:00"),
                      line_type=kind, currency="EUR",
                      cost_amount=None if cost is None else Decimal(cost),
                      amount=Decimal(quantity) * 5, **more)
            db.commit()

        def upload(self, content=FILE, day="2026-06-30", columns=COLUMNS, name="stock.csv", **options):
            options = {"columns": columns, "currency": "EUR"} | options
            data = {"options": json.dumps(options), "snapshot_date": day}
            return client.post(self.url + "/snapshots", data=data,
                               files={"file": (name, content, "text/csv")})

        def view(self, **params):
            response = client.get(self.url, params=params)
            assert response.status_code == 200, response.text
            return response.json()

    shop = Shop()
    shop.company, shop.client, shop.db = company, client, db
    return shop


def _history(shop):
    shop.sale("A", "2026-01-10", "30")
    shop.sale("A", "2026-03-31", "100")                     # El día antes de la ventana.
    shop.sale("A", "2026-04-01", "40", "80")
    shop.sale("A", "2026-05-01", "-5", "-10", LineType.RETURN)
    shop.sale("A", "2026-06-29", "5", "15")                 # Último coste conocido: 3.
    shop.sale("A", "2026-06-30", "100")                     # El día de la foto no cuenta.
    shop.sale("B", "2026-01-10", "10")
    shop.sale("C", "2026-05-01", "9", product_name="Té verde", product_category="Tés")
    shop.sale("D", "2026-06-01", "90")


def test_without_a_snapshot_there_is_nothing_to_show(shop):
    view = shop.view()

    assert view["snapshot"] is None
    assert view["items"] == []


def test_the_snapshot_is_valued_and_compared_with_the_sales(shop):
    _history(shop)

    response = shop.upload()

    assert response.status_code == 201, response.text
    view = shop.view()
    assert view["snapshot"]["snapshot_date"] == "2026-06-30"
    assert view["snapshot"]["filename"] == "stock.csv"
    items = {item["product_ref"]: item for item in view["items"]}
    assert sorted(items) == ["A", "B", "D", "E", "F"]

    a = items["A"]      # 20 + 20 = 40 unidades; 40 vendidas en 90 días.
    assert Decimal(a["quantity"]) == 40
    assert (Decimal(a["unit_cost"]), a["cost_source"], Decimal(a["value"])) == (3, "sales", 120)
    assert Decimal(a["units_sold"]) == 40
    assert Decimal(a["coverage_days"]) == 90
    assert Decimal(a["sell_through"]) == 50
    assert not a["stopped"] and not a["running_out"]

    b = items["B"]      # Última venta el 10/01: 171 días antes de la foto.
    assert (b["cost_source"], Decimal(b["value"])) == ("file", 20)
    assert b["stopped"] and b["days_without_sale"] == 171
    assert b["coverage_days"] is None and Decimal(b["sell_through"]) == 0

    d = items["D"]      # 90 vendidas en 90 días: 10 unidades duran 10 días.
    assert Decimal(d["coverage_days"]) == 10 and d["running_out"]
    assert Decimal(d["sell_through"]) == 90
    assert Decimal(d["value"]) == 15

    assert items["E"]["negative"] and items["E"]["value"] is None
    f = items["F"]
    assert f["value"] is None and f["cost_source"] is None
    assert f["stopped"] and f["never_sold"] and f["days_without_sale"] is None

    assert view["products"] == 5
    assert Decimal(view["units"]) == 62                     # 40 + 5 + 10 + 7.
    assert [(v["currency"], Decimal(v["value"])) for v in view["value"]] == [("EUR", 155)]
    assert [(v["currency"], Decimal(v["value"])) for v in view["stopped_value"]] == [("EUR", 20)]
    assert view["stopped_products"] == 2 and view["negative_products"] == 1
    assert view["products_without_value"] == 1 and view["costs_from_sales"] == 1
    assert view["days_used"] == 90 and view["sales_behind"] is False
    assert [(m["product_ref"], m["product_name"], Decimal(m["units_sold"])) for m in view["missing"]] == [
        ("C", "Té verde", 9)]


def test_the_viewer_chooses_when_a_product_is_running_out(shop):
    _history(shop)
    shop.upload()

    items = shop.view(coverage_days=10)["items"]

    assert [i["product_ref"] for i in items if i["running_out"]] == []      # 10 no es menor que 10.


def test_with_less_than_90_days_of_sales_the_days_there_are_count(shop):
    shop.sale("A", "2026-05-16", "45")      # 45 días antes de la foto.
    shop.upload("Código;Cantidad\nA;10\nB;1\n", columns={"product_ref": "Código", "quantity": "Cantidad"})

    view = shop.view()

    items = {item["product_ref"]: item for item in view["items"]}
    assert view["days_used"] == 45
    assert Decimal(items["A"]["coverage_days"]) == 10       # 45 vendidas en 45 días: 1 al día.
    assert items["B"]["stopped"]
    assert view["sales_behind"] is True and view["last_sale_date"] == "2026-05-16"


def test_with_less_than_30_days_of_sales_there_is_no_coverage(shop):
    shop.sale("A", "2026-06-20", "5")
    shop.upload("Código;Cantidad\nA;10\nB;1\n", columns={"product_ref": "Código", "quantity": "Cantidad"})

    view = shop.view()

    assert view["days_used"] is None and view["history_days"] == 10
    assert all(i["coverage_days"] is None and i["sell_through"] is None and not i["stopped"]
               for i in view["items"])


def test_category_and_store_filters(shop):
    shop.sale("A", "2026-01-01", "1", store="Centro", product_category="Cafés")
    shop.sale("A", "2026-06-01", "90", store="Centro", product_category="Cafés")
    shop.sale("A", "2026-06-02", "45", store="Norte", product_category="Cafés")
    shop.sale("B", "2026-06-02", "9", store="Norte", product_category="Tés")
    shop.upload("Código;Cantidad;Tienda\nA;10;Centro\nA;5;  norte \nB;2;Centro\n",
                columns={"product_ref": "Código", "quantity": "Cantidad", "store": "Tienda"})

    everything = shop.view()
    north = shop.view(store="label:norte")
    teas = shop.view(category="label:tés")

    assert [s["key"] for s in everything["stores"]] == ["label:centro", "label:norte"]
    assert Decimal(everything["units"]) == 17
    a = north["items"][0]       # Norte: 5 unidades y 45 vendidas en 90 días.
    assert (len(north["items"]), Decimal(a["quantity"]), Decimal(a["coverage_days"])) == (1, 5, 10)
    assert [m["product_ref"] for m in north["missing"]] == ["B"]
    assert [i["product_ref"] for i in teas["items"]] == ["B"]
    assert shop.client.get(shop.url, params={"country": "ES"}).status_code == 422


def test_each_confirmed_snapshot_replaces_the_previous_and_only_12_are_kept(shop):
    for number in range(13):
        assert shop.upload(f"Código;Cantidad;Coste\nA;{number};1\n", name=f"{number}.csv").status_code == 201

    listed = shop.client.get(shop.url + "/snapshots").json()

    assert [s["filename"] for s in listed] == [f"{n}.csv" for n in range(12, 0, -1)]
    assert Decimal(shop.view()["units"]) == 12

    assert shop.client.delete(f"{shop.url}/snapshots/{listed[0]['id']}").status_code == 204
    assert Decimal(shop.view()["units"]) == 11       # Vuelve a ser la actual la anterior.
    actions = shop.db.scalars(select(ActivityLog.action)).all()
    assert actions.count("stock.uploaded") == 13 and actions.count("stock.deleted") == 1


def test_the_preview_lists_the_rows_with_errors_without_saving(shop):
    response = shop.client.post(shop.url + "/preview", data={"options": json.dumps(
        {"columns": COLUMNS, "currency": "EUR"})}, files={"file": ("s.csv", FILE, "text/csv")})

    assert response.status_code == 200, response.text
    preview = response.json()
    assert (preview["rows"], preview["rows_with_errors"], preview["products"],
            preview["repeated_rows"], preview["negative_products"]) == (7, 1, 5, 1, 1)
    assert preview["issues"] == [{"row": 8, "column": "Cantidad",
                                  "message": "«abc» no es un número válido"}]
    assert shop.db.scalars(select(StockSnapshot)).all() == []


def test_a_file_without_valid_rows_or_from_the_future_is_rejected(shop):
    assert shop.upload("Código;Cantidad\n;1\n", columns={
        "product_ref": "Código", "quantity": "Cantidad"}).status_code == 422
    assert shop.upload(day="2999-01-01").status_code == 422
    assert shop.upload(columns={"product_ref": "Código", "quantity": "No está"}).status_code == 422
    assert shop.upload(columns={"product_ref": "Código"}).status_code == 422
    assert shop.upload(name="stock.pdf").status_code == 422


def test_excel_files_and_the_columns_are_remembered(shop):
    book = Workbook()
    book.active.append(["SKU", "Unidades", "Descripción"])
    book.active.append([1001, 3, "Taza"])
    out = io.BytesIO()
    book.save(out)
    files = {"file": ("s.xlsx", out.getvalue(), "application/octet-stream")}

    first = shop.client.post(shop.url + "/inspect", files=files).json()
    assert first["suggestions"] == {"product_ref": "SKU", "quantity": "Unidades",
                                    "product_name": "Descripción"}
    assert first["remembered"] is False and first["default_currency"] == "EUR"

    chosen = {"product_ref": "SKU", "quantity": "Unidades"}
    assert shop.client.post(shop.url + "/snapshots", data={
        "options": json.dumps({"columns": chosen}), "snapshot_date": "2026-06-30"},
        files=files).status_code == 201
    again = shop.client.post(shop.url + "/inspect", files=files).json()

    assert again["remembered"] is True and again["suggestions"] == chosen
    assert shop.view()["items"][0]["product_ref"] == "1001"


def test_readers_see_the_stock_but_only_who_imports_changes_it(shop, db, dev_user):
    shop.upload()
    membership = db.scalar(select(CompanyMembership).where(CompanyMembership.user_id == dev_user.id))
    membership.role = Role.READER
    db.commit()

    assert shop.client.get(shop.url).status_code == 200
    assert shop.upload().status_code == 403
    snapshot = shop.client.get(shop.url + "/snapshots").json()[0]["id"]
    assert shop.client.delete(f"{shop.url}/snapshots/{snapshot}").status_code == 403
    assert shop.client.get(shop.url + "/export").status_code == 403


def test_the_product_card_and_the_download(shop):
    _history(shop)
    shop.upload()

    card = shop.client.get(shop.url + "/product", params={"product_ref": "A"}).json()
    absent = shop.client.get(shop.url + "/product", params={"product_ref": "C"}).json()
    download = shop.client.get(shop.url + "/export")

    assert card["snapshot_date"] == "2026-06-30" and Decimal(card["item"]["quantity"]) == 40
    assert absent["snapshot_date"] == "2026-06-30" and absent["item"] is None
    assert download.status_code == 200
    lines = download.content.decode("utf-8-sig").splitlines()
    assert lines[0].startswith("Código;Producto;Categoría;Existencias;")
    assert len(lines) == 6 and lines[1].startswith("A;")


def test_the_data_download_has_the_snapshots(shop):
    shop.upload(name="abril.csv")

    response = shop.client.get(f"/companies/{shop.company.id}/data-download")

    archive = zipfile.ZipFile(io.BytesIO(response.content))
    lines = archive.read("existencias.csv").decode("utf-8-sig").splitlines()
    assert lines[0].startswith("Fecha de la foto;Archivo;Código de producto;")
    assert len(lines) == 6 and lines[1].startswith("2026-06-30;abril.csv;A;")


def test_the_example_company_comes_with_stock(db, client, dev_user):
    company = client.post("/companies/example").json()

    view = client.get(f"/companies/{company['id']}/stock").json()

    assert view["snapshot"]["filename"] == "existencias-de-ejemplo.csv"
    assert view["stopped_products"] >= 2 and view["negative_products"] == 1
    assert any(item["running_out"] for item in view["items"])
    assert [m["product_ref"] for m in view["missing"]] == ["DUL-02"]


# --- Con una clave (D140) ---------------------------------------------------------

def _key(shop, **data):
    response = shop.client.post(f"/companies/{shop.company.id}/api-keys", json={"name": "Almacén"} | data)
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['key']}"}, response.json()


def _send(shop, headers, content=FILE, **data):
    return shop.client.post(shop.url + "/upload", headers=headers, data=data,
                            files={"file": ("almacen.csv", content, "text/csv")})


def test_a_program_uploads_the_stock_read_like_the_last_one(shop):
    headers, key = _key(shop)
    assert (key["kind"], key["profile_id"], key["profile_name"]) == ("stock", None, None)
    assert _send(shop, headers).status_code == 409           # Nadie ha dicho aún qué es cada columna.

    assert shop.upload().status_code == 201
    response = _send(shop, headers, "Código;Cantidad;Coste\nA;11;2\n")

    assert response.status_code == 201, response.text
    assert response.json()["uploaded_with_key"] == "Almacén"
    view = shop.view()
    assert [(i["product_ref"], i["quantity"]) for i in view["items"]] == [("A", "11.000")]
    assert view["snapshot"]["uploaded_with_key"] == "Almacén"


def test_a_file_with_many_bad_rows_is_not_kept(shop):
    headers, _ = _key(shop)
    shop.upload()
    assert _send(shop, headers, "Código;Cantidad;Coste\nA;once;2\nB;1;2\n").status_code == 422
    assert shop.view()["snapshot"]["filename"] == "stock.csv"


def test_each_key_only_does_its_own_thing(shop):
    from app.models import ImportProfile
    from app.services.imports.profiles import load_builtin_profile

    profile = ImportProfile(company_id=shop.company.id, name="TPV",
                            definition=load_builtin_profile("tpv_tienda").model_dump(mode="json"))
    shop.db.add(profile)
    shop.db.commit()
    sales, _ = _key(shop, profile_id=str(profile.id))
    stock, _ = _key(shop)
    shop.upload()
    assert _send(shop, sales).status_code == 403
    response = shop.client.post(f"/companies/{shop.company.id}/imports", headers=stock,
                                files={"file": ("v.csv", b"x", "text/csv")})
    assert response.status_code == 403
    assert shop.client.get(shop.url, headers=stock).status_code == 200      # La sesión, no la clave.
    shop.client.cookies.clear()
    assert shop.client.get(shop.url, headers=stock).status_code == 401
