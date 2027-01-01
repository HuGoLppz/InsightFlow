"""Llevarse todos los datos de una empresa en un ZIP (D96)."""

import csv
import io
import json
import zipfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import insert

from app.api import data_download
from app.core.config import get_settings
from app.models import BatchStatus, ImportProfile, Role, ImportedLine
from app.services import data_export, trial
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company("Tienda Ñandú")
    join(dev_user, company, Role.OWNER)
    db.commit()
    return company


@pytest.fixture
def data(db, company, make_batch, make_line, storage):
    profile = ImportProfile(company_id=company.id, name="Caja/1", definition={"name": "Caja/1"})
    db.add(profile)
    db.flush()
    batches = {}
    for status in (BatchStatus.CONFIRMED, BatchStatus.PENDING_REVIEW):
        batch = make_batch(company, profile, content=status.value.encode())
        batch.status, batch.source_filename = status, f"../{status.value}.csv"
        if status is BatchStatus.CONFIRMED:
            batch.confirmed_at = datetime.now(timezone.utc)
        original = storage / str(company.id) / str(batch.id) / "original.csv"
        original.parent.mkdir(parents=True)
        original.write_bytes(f"original {status.value}".encode())
        batches[status] = batch
    make_line(batches[BatchStatus.CONFIRMED], 2, amount=Decimal("12.5"), product_name="=1+1",
              customer_ref="+34600", quantity=Decimal("-2"), supplier="Loza SL", brand="Arena",
              payment_method="Tarjeta", tax_rate=Decimal("5.2"), customer_email="ana@example.com", customer_name="Ana Ruiz",
              transaction_date=datetime(2026, 3, 31, 22, 30, tzinfo=timezone.utc))
    make_line(batches[BatchStatus.PENDING_REVIEW], 2, amount=Decimal("999"))
    company.timezone = "Europe/Madrid"
    db.commit()
    return batches


def download(client, company):
    return client.get(f"/companies/{company.id}/data-download")


def opened(response) -> zipfile.ZipFile:
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert archive.testzip() is None
    return archive


def read_csv(archive, name) -> list[dict]:
    text = archive.read(name).decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text, newline=""), delimiter=";"))


def test_the_zip_has_the_sales_the_profiles_the_originals_and_a_readme(client, company, data):
    response = download(client, company)
    archive = opened(response)

    assert "tienda-nandu" in response.headers["content-disposition"]
    [line] = read_csv(archive, "ventas.csv")           # Solo las confirmadas.
    assert line["Importe"] == "12,50" and line["Cantidad"] == "-2"
    assert line["Fecha y hora"] == "2026-04-01 00:30:00"
    assert [line[c] for c in ("Proveedor", "Marca", "Forma de pago", "Tipo de impuesto (%)",
                              "Correo del cliente", "Nombre del cliente")] == [
        "Loza SL", "Arena", "Tarjeta", "5,2", "ana@example.com", "Ana Ruiz"]
    # A prueba de fórmulas.
    assert line["Producto"] == "'=1+1" and line["Cliente"] == "'+34600"
    names = archive.namelist()
    assert "LEEME.txt" in names and "ventas.csv" in archive.read("LEEME.txt").decode("utf-8-sig")
    [profile] = [n for n in names if n.startswith("perfiles/")]
    assert json.loads(archive.read(profile))["definition"] == {"name": "Caja/1"}
    originals = [n for n in names if n.startswith("originales/")]
    assert sorted(archive.read(n) for n in originals) == [b"original confirmed", b"original pending_review"]
    # Sin rutas que se salgan de la carpeta.
    assert all(n.count("/") <= 1 and ".." not in n.split("/") for n in names)
    assert {row["Archivo en el ZIP"] for row in read_csv(archive, "cargas.csv")} == set(originals)
    assert get_settings().dev_user_email not in "".join(
        archive.read(n).decode("utf-8", "ignore") for n in names)


def test_a_missing_original_is_said_and_the_rest_comes(client, company, data, storage):
    batch = data[BatchStatus.CONFIRMED]
    (storage / str(company.id) / str(batch.id) / "original.csv").unlink()

    archive = opened(download(client, company))

    assert "" in {row["Archivo en el ZIP"] for row in read_csv(archive, "cargas.csv")}


@pytest.mark.parametrize("role", [Role.ADMIN, Role.ANALYST, Role.READER])
def test_only_the_owner(client, db, dev_user, make_company, join, role):
    company = make_company("Ajena")
    join(dev_user, company, role)
    db.commit()

    assert download(client, company).status_code == 403


def test_also_after_the_trial(client, db, company, data):
    company.trial_ends_at = trial._now() - trial.LENGTH
    db.commit()

    opened(download(client, company))


def test_not_the_shared_account(client, company, monkeypatch):
    monkeypatch.setattr(get_settings(), "shared_account_email", get_settings().dev_user_email)

    assert download(client, company).status_code == 403


def test_one_at_a_time_per_company_and_two_in_all(client, company, data):
    slots = data_download.slots
    assert slots.take(company.id)
    try:
        assert download(client, company).status_code == 429
    finally:
        slots.release(company.id)
    assert slots.take("otra") and slots.take("una más")
    try:
        assert download(client, company).status_code == 429
    finally:
        slots.release("otra")
        slots.release("una más")
    opened(download(client, company))
    opened(download(client, company))       # Al terminar se libera.


def test_it_comes_out_in_pieces(db, company, data, storage, access_to, dev_user):
    batch = data[BatchStatus.CONFIRMED]
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    db.execute(insert(ImportedLine), [
        {"company_id": company.id, "import_batch_id": batch.id, "source_row_number": row,
         "transaction_date": start + timedelta(seconds=row), "line_type": LineType.SALE,
         "amount": Decimal(row), "currency": "EUR", "product_name": f"Producto {row} {row * 7919}"}
        for row in range(10, 20_010)])
    from app.services.access import require_access
    access = require_access(db, user_id=dev_user.id, company_id=company.id)

    pieces = list(data_export.generate(db, access=access, storage=storage))

    assert len(pieces) > 5 and max(map(len, pieces)) < 2_000_000
    assert len(read_csv(zipfile.ZipFile(io.BytesIO(b"".join(pieces))), "ventas.csv")) == 20_001


def test_nothing_of_another_company_goes_in(client, db, dev_user, company, data, make_company, join,
                                            make_batch, make_line):
    other = make_company("Otra")
    join(dev_user, other, Role.OWNER)
    batch = make_batch(other, content=b"otra")
    batch.status, batch.source_filename = BatchStatus.CONFIRMED, "de-la-otra.csv"
    batch.confirmed_at = datetime.now(timezone.utc)
    make_line(batch, product_name="PRODUCTO-DE-LA-OTRA")
    db.commit()

    archive = opened(download(client, company))

    content = "".join(archive.read(n).decode("utf-8", "ignore") for n in archive.namelist())
    assert "PRODUCTO-DE-LA-OTRA" not in content and "de-la-otra" not in content
