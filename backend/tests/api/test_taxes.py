"""El resumen de impuestos en la API y su descarga (D101). Los cálculos: tests/db/test_taxes.py."""

import csv
import io
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from app.models import BatchStatus, Role

pytestmark = pytest.mark.db

YEAR = {"date_from": "2026-01-01", "date_to": "2026-12-31"}


@pytest.fixture
def company(db, make_company, make_batch, make_line):
    company = make_company("Tienda Centro")
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    lines = [(2, 5, "100.00", "5.50", "5.5", "FR"), (3, 5, "200.00", "20.00", "10", "ES"),
             (4, 6, "30.00", "6.30", None, "ES"), (5, 7, "8.00", None, None, None)]
    for row, month, amount, tax, rate, country in lines:
        make_line(batch, row=row, amount=Decimal(amount), currency="EUR", country_code=country,
                  tax_amount=tax and Decimal(tax), tax_rate=rate and Decimal(rate),
                  transaction_date=datetime(2026, month, 10, 12, tzinfo=timezone.utc))
    return company


def test_the_summary(client, dev_user, company, join):
    join(dev_user, company, Role.READER)

    body = client.get(f"/companies/{company.id}/taxes", params=YEAR).json()

    (euros,) = body["by_currency"]
    assert body["granularity"] == "month"
    assert {k: Decimal(euros[k]) for k in ("base", "tax", "total", "untaxed", "net_sales")} == {
        "base": 330, "tax": Decimal("31.8"), "total": Decimal("361.8"), "untaxed": 8,
        "net_sales": 338}
    # Los tipos, sin ceros de más ni exponentes.
    assert [r["rate"] for r in euros["rates"]] == ["10", "5.5", None]
    assert [p["start"] for p in euros["periods"]] == ["2026-05-01", "2026-06-01", "2026-07-01"]
    assert "gestor" not in str(body["definitions"]) and "0 %" in body["definitions"]["untaxed"]


def test_the_download_by_quarter(client, dev_user, company, join):
    join(dev_user, company, Role.ANALYST)
    ask = YEAR | {"currency": "EUR", "granularity": "quarter"}

    response = client.get(f"/companies/{company.id}/taxes/export", params=ask)

    assert response.status_code == 200, response.text
    assert 'filename="tienda-centro_impuestos_eur_2026-01-01_2026-12-31.csv"' in (
        response.headers["content-disposition"])
    assert list(csv.reader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";")) == [
        ["Periodo", "País", "Código ISO", "Tipo de impuesto", "Base (ventas netas)", "Impuesto",
         "Total con impuesto", "Ventas sin impuesto indicado", "Moneda"],
        ["2026-T2", "España", "ES", "10 %", "200,00", "20,00", "220,00", "", "EUR"],
        ["2026-T2", "España", "ES", "Sin tipo", "30,00", "6,30", "36,30", "", "EUR"],
        ["2026-T2", "Francia", "FR", "5,5 %", "100,00", "5,50", "105,50", "", "EUR"],
        ["2026-T3", "Sin país", "", "Sin impuesto indicado", "", "", "", "8,00", "EUR"]]

    book = load_workbook(io.BytesIO(client.get(
        f"/companies/{company.id}/taxes/export", params=ask | {"format": "xlsx"}).content))
    assert book["Datos"]["A2"].value == "2026-T2" and book["Datos"]["E2"].value == 200
    assert "No es una declaración" in str([row for row in book["Información"].values])


def test_a_reader_does_not_download_and_the_period_is_checked(client, dev_user, company, join):
    join(dev_user, company, Role.READER)
    base = f"/companies/{company.id}/taxes"

    assert client.get(f"{base}/export", params=YEAR | {"currency": "EUR"}).status_code == 403
    assert client.get(base, params=YEAR | {"granularity": "week"}).status_code == 422
    backwards = {"date_from": "2026-05-01", "date_to": "2026-01-01"}
    assert client.get(base, params=backwards).status_code == 422
