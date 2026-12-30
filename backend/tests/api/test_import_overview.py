"""POST /companies/{id}/imports/overview: qué trae un archivo que ya se reconoce (D133).

Con un perfil de la empresa y sin guardar nada: cuántas ventas, de qué días y por cuánto. Los
totales salen del mismo motor que la importación. Los del TPV, calculados a mano en
IMPORT_FORMAT.md §4: 1.240,4075 − 30,7438 − 10,2479 − 2,4793 = 1.196,9365 EUR en 4 pedidos.
"""

import uuid
from decimal import Decimal
from pathlib import Path

import pytest

from app.models import Role
from app.services.imports.profiles import load_builtin_profile

pytestmark = pytest.mark.db

EXAMPLES = Path(__file__).resolve().parents[2] / "sample-data" / "examples"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"
TPV = load_builtin_profile("tpv_tienda").model_dump(mode="json")


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.OWNER)
    return company


@pytest.fixture
def make_profile(client, company):
    def make(definition=TPV) -> str:
        response = client.post(f"/companies/{company.id}/profiles", json=definition)
        assert response.status_code == 201, response.text
        return response.json()["id"]
    return make


@pytest.fixture
def overview(client, company):
    def send(profile_id, content: bytes = TPV_CASES.read_bytes(), filename: str = "ventas.csv"):
        return client.post(f"/companies/{company.id}/imports/overview",
                           data={"profile_id": str(profile_id)},
                           files={"file": (filename, content, "application/octet-stream")})
    return send


def test_it_says_what_the_file_brings_without_storing_anything(client, company, overview,
                                                               make_profile, storage):
    response = overview(make_profile())

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["rows_read"], body["rows_with_errors"], body["complete"]) == (16, 6, True)
    assert (body["sales"], body["orders"]) == (5, 4)
    assert {c: Decimal(v) for c, v in body["net_sales"].items()} == {"EUR": Decimal("1196.9365")}
    assert body["first_transaction"].startswith("2025-06-14T08:37")
    assert body["last_transaction"].startswith("2025-06-19T08:05")
    assert body["warnings"] == 2
    assert not storage.exists()
    assert client.get(f"/companies/{company.id}/imports").json()["items"] == []


def test_a_long_file_is_only_read_up_to_a_limit_and_it_says_so(overview, make_profile, monkeypatch):
    monkeypatch.setattr("app.services.imports.overview.MAX_ROWS", 2)

    body = overview(make_profile()).json()

    assert (body["rows_read"], body["complete"]) == (2, False)


def test_without_an_order_column_there_is_no_order_count(overview, make_profile):
    definition = {**TPV, "columns": {k: v for k, v in TPV["columns"].items() if k != "document_id"}}

    assert overview(make_profile(definition)).json()["orders"] is None


def test_each_currency_has_its_own_total(overview, make_profile):
    # D24: nunca se suman monedas distintas.
    definition = {**TPV, "encoding": "utf-8", "csv_delimiter": ",", "skip_rows": 0,
                  "date_format": None, "decimal_separator": ".", "thousands_separator": None,
                  "tax_mode": "excluded", "default_tax_rate": None, "status_values": {},
                  "columns": {"transaction_date": "Fecha", "amount": "Total", "currency": "Moneda"},
                  "country_codes": {}, "duplicate_key": None, "document_status_prefixes": {},
                  "classification_rules": [{"line_type": "sale", "description": "Venta",
                                            "amount_sign": "positive"}]}
    content = b"Fecha,Total,Moneda\n2025-01-01,10,EUR\n2025-01-02,5,USD\n2025-01-03,2,EUR\n"

    body = overview(make_profile(definition), content).json()

    assert {c: Decimal(v) for c, v in body["net_sales"].items()} == {"EUR": Decimal(12),
                                                                    "USD": Decimal(5)}


def test_a_file_without_the_columns_of_the_profile_is_explained(overview, make_profile):
    response = overview(make_profile(), b"Fecha;Importe\n01/01/2025;10,00\n")

    assert response.status_code == 422


def test_a_profile_of_another_company_does_not_exist(overview):
    assert overview(uuid.uuid4()).status_code == 404


def test_an_archived_profile_cannot_be_used(client, company, overview, make_profile):
    profile_id = make_profile()
    assert client.post(f"/companies/{company.id}/profiles/{profile_id}/archive").status_code < 300

    assert overview(profile_id).status_code == 409


def test_a_reader_cannot_ask(client, dev_user, make_company, join):
    company = make_company("Otra")
    join(dev_user, company, Role.READER)

    response = client.post(f"/companies/{company.id}/imports/overview",
                           data={"profile_id": str(uuid.uuid4())},
                           files={"file": ("v.csv", b"a,b\n", "text/csv")})

    assert response.status_code == 403
