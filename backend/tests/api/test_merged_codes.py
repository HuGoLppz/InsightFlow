"""Ningún análisis puede ignorar los códigos unidos (D118).

Se comparan dos empresas con las mismas ventas:

- **la de verdad:** el archivo ya traía un solo código para cada cliente y cada producto;
- **la unida:** traía varios, y alguien los ha unido.

Cada ruta de la API tiene que responder lo mismo en las dos. Si has añadido una ruta y falla
`test_every_route_that_reads_is_listed_here`, añádela a ANALYSES con sus parámetros, o a
NOT_ANALYSES con el motivo.
"""

import io
import itertools
import re
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import insert, select

from app.models import (BatchStatus, CodeKind, ImportedLine, MergedCode, Role, StockItem,
                        StockSnapshot)
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

C = "/companies/{company_id}"
ALL = {"date_from": "2025-01-01", "date_to": "2025-12-31"}
EUR = {"currency": "EUR"}
LATE = {"date_from": "2025-07-01", "date_to": "2025-12-31"}
# Los códigos que traía el archivo y cuentan como otro. Entre los que se piden por su código, el
# que se ha unido: tiene que responder por el principal.
CUSTOMERS = {"c03 ": "C03", "0C05": "C05", "C-05": "C05", "nueve": "C09"}
PRODUCTS = {"p-1": "P1", "P2B": "P2", "P2C": "P2", "p9 bis": "P9"}

# Ruta: (parámetros, si su respuesta cambia al unir). Lo segundo comprueba que los datos de este
# archivo sirven para notar que la ruta ignora las uniones.
ANALYSES = {
    "/indicators": (LATE, False),
    "/indicators/evolution": (ALL | {"granularity": "month"}, False),
    "/indicators/coverage": ({}, False),
    "/indicators/why": ({"date_from": "2025-09-01", "date_to": "2025-12-31"}, True),
    "/rfm": (ALL, True),
    "/rfm/customers": (ALL | EUR, True),
    "/rfm/distribution": (ALL | EUR, True),
    "/segments": (ALL | EUR, True),
    "/segments/customers": (ALL | EUR, True),
    "/segments/customers/export": (ALL | EUR | {"format": "csv"}, True),
    "/segments/contacts": (ALL | EUR, True),
    "/segments/contacts/export": (ALL | EUR | {"format": "klaviyo"}, True),
    "/countries": (ALL, True),
    "/countries/evolution": (ALL | EUR | {"country": "ES"}, False),
    "/countries/export": (ALL | EUR | {"format": "csv"}, True),
    "/regions": (ALL | {"country": "ES"}, True),
    "/regions/evolution": (ALL | EUR | {"country": "ES", "region": "label:madrid"}, False),
    "/regions/export": (ALL | EUR | {"country": "ES", "format": "csv"}, True),
    "/origins": (ALL | {"dimension": "store"}, True),
    "/origins/values": ({}, False),
    "/origins/export": (ALL | EUR | {"dimension": "store", "format": "csv"}, True),
    "/products": (ALL | EUR, True),
    "/products/summary": (ALL, True),
    "/products/evolution": (ALL | EUR | {"product_ref": "p-1"}, True),
    "/products/comparison": (ALL | EUR | {"product_ref": ["P1", "p-1", "P2C"]}, True),
    "/products/together": (ALL | EUR | {"product": "p-1"}, True),
    "/products/stopping": (EUR, True),
    "/products/groups": (ALL | EUR, True),
    "/products/export": (ALL | EUR | {"format": "csv"}, True),
    "/categories": (ALL, True),
    "/categories/comparison": (ALL | EUR | {"category": ["label:cocina"]}, False),
    "/categories/export": (ALL | EUR | {"format": "csv"}, True),
    "/models": (ALL, True),
    "/models/detail": (ALL | EUR | {"model": "label:taza"}, True),
    "/models/together": (ALL | EUR | {"model": "label:taza"}, False),
    "/models/export": (ALL | EUR | {"format": "csv"}, True),
    "/customers/detail": (ALL | EUR | {"customer": "C-05"}, True),
    "/customers/rhythm": (EUR | {"customer": "C-05"}, True),
    "/customers/documents": (ALL | EUR | {"customer": "C-05"}, True),
    "/customers/products": (ALL | EUR | {"customer": "C-05"}, True),
    "/customers/segment": (ALL | EUR | {"customer": "C-05"}, True),
    "/customers/lapsing": (EUR, True),
    "/customers/declining": (EUR, False),
    "/customers/dropped-products": (EUR, True),
    "/customers/lapsing/contacts": (EUR, True),
    "/customers/lapsing/contacts/export": (EUR | {"format": "mailchimp"}, True),
    "/returns": (ALL | EUR, False),
    "/returns/evolution": (ALL | EUR, False),
    "/returns/products": (ALL | EUR, True),
    "/returns/categories": (ALL | EUR, False),
    "/returns/promotions": (ALL, False),
    "/new-customers": (LATE, True),
    "/new-customers/evolution": (ALL | EUR | {"granularity": "month"}, True),
    "/cohorts": (EUR, True),
    "/cohorts/spend": (EUR, True),
    "/cohorts/second-purchase": (ALL | EUR, True),
    "/sales-times": (ALL, False),
    "/taxes": (ALL, False),
    "/taxes/export": (ALL | EUR | {"format": "csv"}, False),
    "/reconciliation": (ALL | EUR | {"total": "0"}, False),
    "/targets": ({"year": 2025}, False),
    "/targets/progress": ({}, False),
    "/indicators/forecast": ({}, False),
    "/alerts": ({}, False),
    "/today/movers": (ALL, False),          # Por categoría; por producto, más abajo.
    "/today/pace": (ALL, False),
    "/today/attention": ({}, True),
    "/stock": ({}, True),
    "/stock/product": ({"product_ref": "p-1"}, True),
    "/stock/export": ({"format": "csv"}, True),
    "/stock/orders": ({"safety_days": 180, "cover_days": 365}, True),
    "/stock/orders/export": ({"format": "csv", "safety_days": 180, "cover_days": 365}, True),
    "/search": ({"q": "C05"}, True),
    "/orders": ({"number": "D5"}, True),
    "/reports/catalog": ({}, False),
    "/reports/run": (ALL | {"group": ["customer", "product"], "figure": ["net_sales", "orders", "units"]},
                     True),
    "/reports/export": (ALL | {"group": ["product", "customer"], "figure": ["net_sales"], "format": "csv"},
                        True),
}
NOT_ANALYSES = {
    "": "Los datos de la empresa, no sus ventas.",
    "/profiles": "Los perfiles de importación.",
    "/profiles/{profile_id}": "Un perfil de importación.",
    "/imports": "Las cargas: lo que traía cada archivo, sin tocar.",
    "/imports/{batch_id}": "Una carga: lo que traía el archivo, sin tocar.",
    "/imports/{batch_id}/issues": "Lo que se avisó al importar.",
    "/imports/{batch_id}/overlaps": "Si una línea ya estaba importada se mira con el archivo original (D69).",
    "/members": "Personas.",
    "/invitations": "Personas.",
    "/api-keys": "Claves de subida.",
    "/assistant-keys": "Claves de asistente. Lo que responde /mcp: test_assistant.py.",
    "/connections": "Las tiendas conectadas.",
    "/alert-subscription": "Si se reciben los avisos por correo.",
    "/report-subscription": "Si se recibe el informe por correo.",
    "/saved-views": "Pantallas guardadas: no llevan códigos.",
    "/notes": "Textos.",
    "/report-downloads": "Qué vistas se mandan por correo: ni cifras ni códigos.",
    "/activity": "Quién hizo qué.",
    "/data-download": "Lleva los dos códigos: test_the_full_download_has_both_codes.",
    "/stock/snapshots": "Los archivos de existencias subidos.",
    "/benchmark": "Compara cifras que ya dan otros análisis de esta lista.",
    "/merges": "Las propias uniones: test_merges.py.",
    "/merges/group": "Las propias uniones: test_merges.py.",
    "/merges/suggestions": "Las propias uniones: test_merges.py.",
}


def sales(customers: dict, products: dict) -> list[dict]:
    """Un año de ventas de 24 clientes. Los que tienen varios códigos los alternan; `customers` y
    `products` dicen con cuál acaba cada uno."""
    aliases = {"C03": ["C03", "c03 "], "C05": ["C05", "0C05", "C-05"], "C09": ["nueve", "C09"]}
    products_of = {1: ["P1", "p-1"], 2: ["P2", "P2B", "P2C"]}
    lines, number = [], itertools.count(1)
    for i in range(1, 25):
        name = f"C{i:02}"
        every, until = 12 + i * 2, 200 if i % 3 == 0 else 360
        for visit, day in enumerate(range(i, until, every)):
            document = f"D{next(number)}"
            codes = aliases.get(name, [name])
            customer = codes[visit % len(codes)]
            for p in (1, 2, 3 + (i + visit) % 5):
                if p == 5 and day > 150:        # Uno que se deja de vender.
                    continue
                forms = products_of.get(p, [f"P{p}"])
                product = forms[visit % len(forms)]
                returned = (visit + p) % 7 == 6
                lines.append({
                    "transaction_date": datetime(2025, 1, 1, 12, tzinfo=timezone.utc) + timedelta(days=day),
                    "line_type": LineType.RETURN if returned else LineType.SALE,
                    "document_id": document, "customer_ref": customers.get(customer, customer),
                    "product_ref": products.get(product, product), "product_name": f"Producto {p}",
                    "product_category": "Cocina" if p < 4 else "Baño",
                    "product_model": "Taza", "product_size": f"{p}00 ml",
                    "quantity": Decimal(-1 if returned else p), "currency": "EUR",
                    "amount": Decimal(-p if returned else p * i), "country_code": "ES",
                    "region": "Madrid", "store": "Centro", "customer_email": f"{customer.strip().lower()}@example.com"})
    # Los parados: un producto con dos códigos que se vendía cada poco y ya no.
    for visit in range(8):
        lines.append(lines[0] | {
            "transaction_date": datetime(2025, 3, 1, 12, tzinfo=timezone.utc) + timedelta(days=visit * 10),
            "document_id": f"E{visit}", "line_type": LineType.SALE, "amount": Decimal(9), "quantity": Decimal(1),
            "product_ref": products.get("p9 bis", "p9 bis") if visit % 2 else "P9", "product_name": "Parado"})
    return lines


@pytest.fixture
def new_company(db, dev_user, make_company, join, make_batch):
    def new(name, lines, products=None):
        company = make_company(name)
        join(dev_user, company, Role.OWNER)
        batch = make_batch(company)
        batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime(2026, 1, 1, tzinfo=timezone.utc)
        batch.profile_snapshot = {"columns": {"store": "Tienda"}}
        db.execute(insert(ImportedLine), [
            {"company_id": company.id, "import_batch_id": batch.id, "source_row_number": row} | line
            for row, line in enumerate(lines, 2)])
        # Existencias de los mismos códigos (D102): en «La de verdad», ya sumadas en el principal.
        photo = StockSnapshot(company_id=company.id, snapshot_date=date(2025, 12, 31), filename="e.csv",
                              currency="EUR", reading={}, created_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        db.add(photo)
        db.flush()
        stock = Counter()
        for quantity, code in enumerate(["P1", "p-1", "P2", "P2B", "P2C", "P3", "P9", "p9 bis"], 10):
            stock[(products or {}).get(code, code)] += quantity
        db.add_all(StockItem(company_id=company.id, snapshot_id=photo.id, store_key="none", product_ref=ref,
                             quantity=quantity, unit_cost=Decimal(2)) for ref, quantity in stock.items())
        db.commit()
        return company
    return new


@pytest.fixture
def ask(client):
    """La respuesta de cada análisis, sin lo que cambia de una empresa a otra."""
    mains = CUSTOMERS | PRODUCTS

    def main_of(value):
        return [mains.get(v, v) for v in value] if isinstance(value, list) else mains.get(value, value)

    def get(company, *, only_mains=False):
        found = {}
        for path, (params, _) in ANALYSES.items():
            if only_mains:      # En la de verdad, los demás códigos no existen.
                params = {name: main_of(value) for name, value in params.items()}
            response = client.get(C.format(company_id=company.id) + path, params=params)
            assert response.status_code == 200, (path, response.text)
            found[path] = re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27}", "id", response.text)
        return found
    return get


def merge_all(client, company):
    ids = []
    for kind, codes in (("customer", CUSTOMERS), ("product", PRODUCTS)):
        for code, main in codes.items():
            response = client.post(C.format(company_id=company.id) + "/merges",
                                   json={"kind": kind, "code": code, "main_code": main})
            assert response.status_code == 201, response.text
            ids.append(response.json()["id"])
    return ids


def test_every_route_that_reads_is_listed_here(client):
    routes = {path.removeprefix(C) for path, operations in client.get("/openapi.json").json()["paths"].items()
              if path.startswith(C) and "get" in operations}

    assert routes == set(ANALYSES) | set(NOT_ANALYSES), (
        "Añade cada ruta nueva a ANALYSES o a NOT_ANALYSES, en tests/api/test_merged_codes.py")
    assert not set(ANALYSES) & set(NOT_ANALYSES)


def test_every_analysis_treats_merged_codes_as_one(client, new_company, ask):
    truth = ask(new_company("La de verdad", sales(CUSTOMERS, PRODUCTS), PRODUCTS), only_mains=True)
    company = new_company("La unida", sales({}, {}))
    before = ask(company)
    ids = merge_all(client, company)

    merged = ask(company)

    ignored = sorted(path for path in ANALYSES if merged[path] != truth[path])
    assert not ignored, f"estos análisis no tienen en cuenta los códigos unidos: {ignored}"
    # Y los datos sirven para notarlo.
    changed = {path for path in ANALYSES if merged[path] != before[path]}
    assert changed == {path for path, (_, changes) in ANALYSES.items() if changes}

    # Deshacer lo deja todo exactamente como estaba.
    for merge_id in ids:
        assert client.delete(f"/companies/{company.id}/merges/{merge_id}").status_code == 204
    assert ask(company) == before


def test_the_totals_of_the_panel_never_change(client, new_company):
    company = new_company("La unida", sales({}, {}))

    def panel():
        return [client.get(f"/companies/{company.id}{path}", params=ALL | params).json()
                for path, params in (("/indicators", {}), ("/indicators", {"store": "label:centro"}),
                                     ("/indicators/evolution", {"granularity": "day"}))]
    before = panel()
    merge_all(client, company)

    assert panel() == before
    assert Decimal(before[0]["current"]["by_currency"][0]["net_sales"]["value"]) == sum(line["amount"] for line in sales({}, {}))


def test_what_moves_by_product_joins_merged_codes(client, new_company):
    """Sin categorías, la tabla de «Hoy» va por productos (D131): entonces sí se nota."""
    def movers(company):
        response = client.get(f"/companies/{company.id}/today/movers", params=LATE | {"compare": "previous"})
        assert response.status_code == 200, response.text
        block = response.json()["by_currency"][0]
        assert block["rows_are"] == "product"
        return block

    def bare(lines):
        return [line | {"product_category": None} for line in lines]

    truth = movers(new_company("La de verdad", bare(sales(CUSTOMERS, PRODUCTS)), PRODUCTS))
    company = new_company("La unida", bare(sales({}, {})))
    before = movers(company)
    merge_all(client, company)

    assert movers(company) == truth
    assert before != truth


def test_the_imported_lines_are_never_touched(db, client, new_company):
    company = new_company("La unida", sales({}, {}))
    columns = [c for c in ImportedLine.__table__.c]
    rows = select(*columns).where(ImportedLine.company_id == company.id).order_by(ImportedLine.id)
    before = db.execute(rows).all()

    merge_all(client, company)

    assert db.execute(rows).all() == before


def test_the_full_download_has_both_codes(client, new_company):
    company = new_company("La unida", sales({}, {}))
    merge_all(client, company)

    content = client.get(f"/companies/{company.id}/data-download").content

    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        header, *rows = archive.read("ventas.csv").decode("utf-8-sig").splitlines()
    header = header.split(";")
    found = {(row[header.index("Cliente")], row[header.index("Cliente principal")],
              row[header.index("Código de producto")], row[header.index("Código de producto principal")])
             for row in (line.split(";") for line in rows)}
    assert {(c, m) for c, m, *_ in found} >= set(CUSTOMERS.items()) | {("C05", "C05"), ("C01", "C01")}
    assert {(p, m) for *_, p, m in found} >= set(PRODUCTS.items()) | {("P1", "P1"), ("P3", "P3")}


def test_only_the_import_reads_the_lines_without_the_merges():
    """Un análisis que leyera de ImportedLine o de SearchEntry se saltaría las uniones."""
    app = Path(__file__).resolve().parents[2] / "app"
    allowed = {"services/customer_erasure.py", "models/imports.py", "models/merges.py", "models/__init__.py",
               "services/imports/cleanup.py", "services/imports/overlaps.py",
               "services/imports/persistence.py", "services/company_deletion.py",
               "services/search.py",        # search.entries aplica las uniones.
               "services/imports/auto_confirm.py", "services/imports/queue.py",     # Miran cargas.
               "services/shops/connections.py", "services/customer_names.py"}       # Y este, las aplica.
    found = {path.relative_to(app).as_posix() for path in app.rglob("*.py")
             if re.search(r"\b(ImportedLine|SearchEntry|sales_lines)\b",
                          path.read_text(encoding="utf-8").replace("counted_sales_lines", ""))}
    assert found - allowed <= {"services/imports/pipeline.py"}, (       # Solo la nombra.
        "Lee las ventas de SalesLine, que ya trae los códigos unidos")
    assert MergedCode.kind.type.enums == [k.value for k in CodeKind]
