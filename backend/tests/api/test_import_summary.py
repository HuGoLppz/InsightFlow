"""El resumen de una carga tiene un esquema fijo en la API (T38)."""

import dataclasses
from decimal import Decimal

import pytest

from app.models import Role
from app.schemas.imports import BatchSummaryOut
from app.services.imports.canonical import LineType
from app.services.imports.persistence import summary_to_json
from app.services.imports.pipeline import ImportSummary


def test_the_schema_has_exactly_the_fields_of_the_importer():
    assert set(BatchSummaryOut.model_fields) == {f.name for f in dataclasses.fields(ImportSummary)}


@pytest.mark.db
def test_the_openapi_contract_describes_every_field_as_present(client):
    schemas = client.get("/openapi.json").json()["components"]["schemas"]

    assert set(schemas["BatchSummaryOut"]["required"]) == set(BatchSummaryOut.model_fields)


def test_amounts_keep_their_decimals_as_text():
    stored = summary_to_json(ImportSummary(
        file_name="v.csv", file_sha256="a" * 64,
        amount_by_currency={"EUR": {LineType.SALE: Decimal("10.5000")}}))

    assert BatchSummaryOut.model_validate(stored).model_dump(mode="json") == stored


@pytest.mark.db
def test_a_batch_shows_it(client, db, dev_user, make_company, join, make_batch):
    company = make_company("Tienda")
    join(dev_user, company, Role.OWNER)
    batch = make_batch(company)
    batch.summary = summary_to_json(ImportSummary(file_name="v.csv", file_sha256="a" * 64, rows_read=3))
    db.commit()

    summary = client.get(f"/companies/{company.id}/imports/{batch.id}").json()["summary"]

    assert summary == batch.summary


@pytest.mark.db
def test_a_batch_gives_its_net_sales_by_currency(client, db, dev_user, make_company, join, make_batch):
    # D1: ventas, anulaciones, devoluciones y descuentos; los envíos no. D24: sin sumar monedas.
    company = make_company("Tienda")
    join(dev_user, company, Role.OWNER)
    batch = make_batch(company)
    batch.summary = summary_to_json(ImportSummary(
        file_name="v.csv", file_sha256="a" * 64,
        amount_by_currency={
            "EUR": {LineType.SALE: Decimal("100"), LineType.RETURN: Decimal("-10"),
                    LineType.DISCOUNT: Decimal("-5"), LineType.SHIPPING: Decimal("4")},
            "USD": {LineType.SALE: Decimal("7")}}))
    db.commit()

    body = client.get(f"/companies/{company.id}/imports/{batch.id}").json()

    assert {c: Decimal(v) for c, v in body["net_sales"].items()} == {"EUR": Decimal(85), "USD": Decimal(7)}
