"""POST /companies/{id}/imports/preview: probar un perfil sin guardarlo (tarea 2 del asistente).

Recibe el archivo y la definición de un perfil, que todavía no existe, y
devuelve cómo quedan las primeras filas. No guarda el archivo, ni el perfil, ni
crea ninguna carga.
"""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.models import CompanyMembership, Role
from app.services.imports.profiles import load_builtin_profile

pytestmark = pytest.mark.db

EXAMPLES = Path(__file__).resolve().parents[2] / "sample-data" / "examples"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"
COST_PROFILE = Path(__file__).resolve().parents[1] / "fixtures" / "tienda_costes_profile.json"
TPV = load_builtin_profile("tpv_tienda").model_dump(mode="json")


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.OWNER)
    return company


@pytest.fixture
def preview(client, company):
    def send(profile: dict | str = TPV, content: bytes = TPV_CASES.read_bytes(),
             filename: str = "ventas.csv"):
        text = profile if isinstance(profile, str) else json.dumps(profile)
        return client.post(f"/companies/{company.id}/imports/preview", data={"profile": text},
                           files={"file": (filename, content, "application/octet-stream")})
    return send


def test_the_first_rows_are_transformed_without_storing_anything(client, company, preview, storage):
    response = preview()

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["complete"] is True
    summary = body["summary"]
    assert (summary["rows_read"], summary["rows_imported"], summary["rows_with_errors"]) == (16, 9, 6)
    assert summary["currencies"] == ["EUR"]
    assert summary["line_type_counts"]["sale"] > 0
    first = body["lines"][0]
    assert (first["source_row_number"], first["document_id"], first["line_type"]) == (3, "T1001", "sale")
    assert first["amount"] == "19.6694"        # Importes como texto, sin impuestos (D10).
    assert first["currency"] == "EUR"
    assert any(issue["level"] == "error" and issue["row"] for issue in body["issues"])
    assert not storage.exists()
    assert client.get(f"/companies/{company.id}/imports").json()["items"] == []
    assert client.get(f"/companies/{company.id}/profiles").json() == []


def test_the_cost_of_each_line_is_shown_and_asked_how_it_comes(preview):
    # D79: 10 unidades × 4,00 de coste.
    definition = json.loads(COST_PROFILE.read_text(encoding="utf-8"))
    content = (EXAMPLES / "tienda_costes_cases.csv").read_bytes()

    response = preview(definition, content)
    assert Decimal(response.json()["lines"][0]["cost_amount"]) == Decimal("40")

    del definition["cost_basis"]
    response = preview(definition, content)
    assert response.status_code == 422
    assert "columna de coste" in response.json()["detail"][0]["msg"]


def test_an_invalid_profile_is_explained_in_spanish(preview):
    without_date = TPV | {"columns": {k: v for k, v in TPV["columns"].items() if k != "transaction_date"}}

    response = preview(without_date)

    assert response.status_code == 422
    assert [error["msg"] for error in response.json()["detail"]] == [
        "El perfil debe indicar la columna de transaction_date."]


def test_a_profile_that_is_not_json_is_explained(preview):
    response = preview("esto no es json")

    assert response.status_code == 422
    assert [error["msg"] for error in response.json()["detail"]] == ["La petición no es un JSON válido."]


def test_a_profile_is_required(client, company):
    response = client.post(f"/companies/{company.id}/imports/preview",
                           files={"file": ("ventas.csv", TPV_CASES.read_bytes(), "text/csv")})

    assert response.status_code == 422
    assert [error["msg"] for error in response.json()["detail"]] == ["Falta «Perfil»."]


def test_columns_the_file_does_not_have_are_explained(preview):
    response = preview(TPV | {"columns": TPV["columns"] | {"customer_ref": "Socio"}})

    assert response.status_code == 422
    assert "Faltan columnas en el archivo: Socio" in response.json()["detail"]


def test_only_csv_and_excel_files_are_accepted(preview):
    response = preview(filename="ventas.txt")

    assert response.status_code == 422
    assert ".csv" in response.json()["detail"]


def test_a_file_over_the_size_limit_is_refused(preview, monkeypatch):
    monkeypatch.setattr("app.api.imports.MAX_FILE_BYTES", 100)

    assert preview().status_code == 413


@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_only_roles_that_import_can_preview(db, dev_user, company, preview, role):
    db.get(CompanyMembership, (company.id, dev_user.id)).role = role
    db.flush()

    assert preview().status_code == 403


def test_a_validator_message_of_the_profile_reaches_the_user(preview):
    response = preview(TPV | {"timezone": "Madrid"})

    assert response.status_code == 422
    assert [error["msg"] for error in response.json()["detail"]] == [
        "Zona horaria desconocida: Madrid."]
    assert response.json()["detail"][0]["loc"] == ["body", "timezone"]
