"""Cada zona del servidor en inglés y en francés (D119): respuestas, descargas, correos y el
asistente. Los textos españoles los prueban los tests de cada zona."""

import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from app import i18n
from app.services import data_export
from app.services.imports import suggestions
from app.models import BatchStatus, ReportFrequency, Role

from tests.db.test_scheduled_downloads import (mailer, report, schedule, send,  # noqa: F401
                                               world)

from .test_assistant import ARGUMENTS, EMAIL, Assistant, lines, make_shop
from .test_assistant_keys import create

pytestmark = pytest.mark.db

YEAR = {"date_from": "2026-01-01", "date_to": "2026-12-31"}


def _in(language: str) -> dict[str, str]:
    return {"Accept-Language": language}


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda")
    join(dev_user, company, Role.OWNER)
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, amount in enumerate(("1234.50", "10"), start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 5, row, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), currency="EUR", document_id=f"D-{row}",
                  quantity=Decimal(1), product_ref="P1", product_name="Taza", country_code="ES")
    db.commit()
    return company


@pytest.mark.parametrize("language, definition, error", [
    ("en", "They are not 0% sales", "they are already the same product"),
    ("fr", "Ce ne sont pas des ventes à 0\u00a0%", "ce sont déjà le même produit"),
])
def test_analysis_and_company_answers(client, company, language, definition, error):
    body = client.get(f"/companies/{company.id}/taxes", params=YEAR, headers=_in(language)).json()
    assert definition in body["definitions"]["untaxed"]
    response = client.post(f"/companies/{company.id}/merges", headers=_in(language),
                           json={"kind": "product", "code": "P1", "main_code": "P1"})
    assert response.json()["detail"] == error


@pytest.mark.parametrize("language, delimiter, title, country, amount", [
    ("en", ",", "Net sales", "Spain", "1244.50"),
    ("fr", ";", "Ventes nettes", "Espagne", "1244,50"),
])
def test_an_exported_table(client, company, language, delimiter, title, country, amount):
    response = client.get(f"/companies/{company.id}/countries/export", params=YEAR | {"currency": "EUR"},
                          headers=_in(language))
    assert response.status_code == 200, response.text
    header, row, *_rest = csv.reader(io.StringIO(response.content.decode("utf-8-sig")),
                                     delimiter=delimiter)
    assert title in header
    assert country in row and amount in row


@pytest.mark.parametrize("language, readme, sales, first, said", [
    ("en", "README.txt", "sales.csv", "Date and time", "Separated by “,” with a decimal point"),
    ("fr", "LISEZMOI.txt", "ventes.csv", "Date et heure", "Séparées par «\u00a0;\u00a0»"),
])
def test_the_zip_with_everything(client, company, language, readme, sales, first, said):
    response = client.get(f"/companies/{company.id}/data-download", headers=_in(language))
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert said in archive.read(readme).decode("utf-8-sig")
        delimiter = "," if language == "en" else ";"
        rows = list(csv.reader(io.StringIO(archive.read(sales).decode("utf-8-sig")),
                               delimiter=delimiter))
    assert rows[0][0] == first and len(rows) == 3


@pytest.mark.parametrize("language, sheet_header, stock_name", [
    ("en", "Cost per unit", "stock"), ("fr", "Coût unitaire", "stock")])
def test_the_stock_and_its_file_errors(client, company, language, sheet_header, stock_name):
    url = f"/companies/{company.id}/stock"
    upload = {"file": ("s.csv", b"Code;Quantity\nP1;5\nP2;x\n")}
    options = json.dumps({"columns": {"product_ref": "Code", "quantity": "Quantity"}})
    preview = client.post(f"{url}/preview", headers=_in(language), files=upload,
                          data={"options": options})
    assert preview.status_code == 200, preview.text
    assert ("is not a valid number" if language == "en"
            else "n’est pas un nombre valide") in preview.text
    saved = client.post(f"{url}/snapshots", headers=_in(language), files=upload,
                        data={"options": options, "snapshot_date": "2026-05-31"})
    assert saved.status_code == 201, saved.text
    exported = client.get(f"{url}/export", headers=_in(language))
    header = exported.content.decode("utf-8-sig").splitlines()[0]
    assert sheet_header in header
    assert stock_name in exported.headers["content-disposition"]


@pytest.mark.parametrize("language, subject, body, header", [
    ("en", "Tienda Sol: Ventas por mes, November 2026", "Data up to 29/11/2026", "Month"),
    ("fr", "Tienda Sol : Ventas por mes, novembre 2026", "29/11/2026", "Mois"),
])
def test_a_monthly_scheduled_download(db, world, mailer, language, subject, body,  # noqa: F811
                                      header):
    company, _owner, ana = world
    ana.language = language
    schedule(db, company, ana, report(db, company, ana), ReportFrequency.MONTHLY)

    assert send(db, mailer) == 1

    mail, = mailer.sent
    assert mail.subject.replace("\u00a0", " ") == subject.replace("\u00a0", " ")
    assert body in mail.text
    attachment, = mail.attachments
    book = load_workbook(io.BytesIO(attachment.content), read_only=True)
    first = next(book[book.sheetnames[0]].iter_rows(values_only=True))
    assert first[0] == header
    assert i18n.language() == "es"              # Al salir se vuelve al de antes.


@pytest.mark.parametrize("language, title, hidden", [
    ("es", "Ficha de un cliente", "[correo oculto]"),
    ("en", "Customer profile", "[email hidden]"),
    ("fr", "Fiche client", "[email masqué]"),
])
def test_the_assistant_speaks_the_language_of_the_key_and_gives_no_email(
        client, db, dev_user, make_company, join, make_batch, language, title, hidden):
    shop = make_company("Tienda asistente")
    join(dev_user, shop, Role.OWNER)
    make_shop(db, make_batch, shop, lines())
    token = create(client, shop, include_customers=True)["key"]
    dev_user.language = language
    db.commit()
    assistant = Assistant(client, token)

    tools = assistant.send("tools/list").json()["result"]["tools"]
    assert {tool["name"] for tool in tools} == set(ARGUMENTS)       # Los nombres no cambian.
    assert title in {tool["title"] for tool in tools}
    everything = ""
    for name, arguments in ARGUMENTS.items():
        found = json.dumps(assistant.call(name, arguments), ensure_ascii=False)
        assert not EMAIL.search(found), name
        everything += found
    assert hidden in everything


def test_the_headers_of_our_own_download_are_recognised_in_the_three_languages():
    found = {}
    for language in ("es", "en", "fr"):
        with i18n.use(language):
            header = [i18n._(title) for title, *_rest in data_export._SALES]
        found[language] = set(suggestions.suggest_columns(header))
    assert "country" in found["es"]
    assert found["es"] <= found["en"] and found["es"] <= found["fr"]
