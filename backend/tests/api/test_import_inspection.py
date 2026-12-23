"""POST /companies/{id}/imports/inspect: leer un archivo sin guardarlo (T36).

Lo usa el asistente antes de que exista un perfil: el archivo llega, se lee en
una carpeta temporal y se borra. No se crea ninguna carga ni se guarda nada.
"""

import zipfile
from pathlib import Path

import openpyxl
import pytest

from app.models import CompanyMembership, Role
from app.services.imports.profiles import load_builtin_profile

pytestmark = pytest.mark.db

EXAMPLES = Path(__file__).resolve().parents[2] / "sample-data" / "examples"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"
TPV = load_builtin_profile("tpv_tienda")


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.OWNER)
    return company


@pytest.fixture
def inspect(client, company):
    def send(content: bytes = TPV_CASES.read_bytes(), filename: str = "ventas.csv", **form):
        return client.post(f"/companies/{company.id}/imports/inspect",
                           data={k: str(v) for k, v in form.items()},
                           files={"file": (filename, content, "application/octet-stream")})
    return send


def test_a_csv_is_described_without_storing_anything(client, company, inspect, storage):
    response = inspect()

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["format"] == "csv"
    assert body["sheets"] == []
    assert body["reading"] == {"encoding": "cp1252", "csv_delimiter": ";", "skip_rows": 1,
                               "sheet_name": None}
    assert body["columns"] == list(TPV.columns.values())
    assert body["sample_rows"][0][:3] == ["L001", "T1001", "14/06/2025"]
    assert body["distinct_values"]["Estado"] == ["Anulado", "Completado", "Devuelto", "En tránsito",
                                                 "Pendiente"]
    assert (body["rows_scanned"], body["scan_complete"]) == (16, True)
    assert body["suggestions"] == TPV.columns
    assert not storage.exists()
    assert client.get(f"/companies/{company.id}/imports").json()["items"] == []


def test_the_reading_options_chosen_are_used(inspect):
    body = inspect(skip_rows=0, encoding="cp1252", csv_delimiter=";").json()

    assert body["reading"]["skip_rows"] == 0
    assert body["columns"][0] == "Exportación TPV - Tienda Centro (datos ficticios)"


def test_the_company_profiles_say_whether_they_fit(client, company, inspect):
    profile_id = client.post(f"/companies/{company.id}/profiles",
                             json=TPV.model_dump(mode="json")).json()["id"]
    other = load_builtin_profile("online_retail").model_dump(mode="json")
    other_id = client.post(f"/companies/{company.id}/profiles", json=other).json()["id"]

    fits = {fit["id"]: fit for fit in inspect().json()["profiles"]}

    assert fits[profile_id] == {"id": profile_id, "name": TPV.name, "fits": True,
                                "missing_columns": [], "problem": None}
    assert fits[other_id]["fits"] is False
    assert "codificación" in fits[other_id]["problem"]


def test_an_excel_lists_its_sheets(inspect, tmp_path):
    book = openpyxl.Workbook()
    book.active.title = "Ventas"
    book.active.append(["Fecha", "Importe"])
    book.active.append(["2025-01-01", 10])
    book.create_sheet("Notas")
    path = tmp_path / "libro.xlsx"
    book.save(path)

    body = inspect(content=path.read_bytes(), filename="libro.xlsx").json()

    assert (body["format"], body["sheets"]) == ("xlsx", ["Ventas", "Notas"])
    assert body["reading"] == {"encoding": None, "csv_delimiter": None, "skip_rows": 0,
                               "sheet_name": "Ventas"}
    assert body["sample_rows"] == [["2025-01-01", "10"]]


# --- Archivos que no se pueden leer y opciones no válidas -------------------------

def test_a_file_that_cannot_be_read_is_explained(inspect):
    response = inspect(content=b"esto no es un libro de Excel", filename="libro.xlsx")

    assert response.status_code == 422
    assert "Excel" in response.json()["detail"]


def test_an_unknown_encoding_is_explained(inspect):
    response = inspect(encoding="klingon")

    assert response.status_code == 422
    assert "codificación" in response.json()["detail"]


@pytest.mark.parametrize(("form", "expected"), [
    ({"csv_delimiter": ";;"}, "Separador: admite como mucho 1 caracteres."),
    ({"skip_rows": -1}, "Filas antes de la cabecera: tiene que ser como mínimo 0."),
])
def test_invalid_reading_options_are_explained_in_spanish(inspect, form, expected):
    response = inspect(**form)

    assert response.status_code == 422
    assert [error["msg"] for error in response.json()["detail"]] == [expected]


def test_only_csv_and_excel_files_are_accepted(inspect):
    response = inspect(filename="ventas.txt")

    assert response.status_code == 422
    assert ".csv" in response.json()["detail"]


def test_a_file_over_the_size_limit_is_refused(inspect, monkeypatch):
    monkeypatch.setattr("app.api.imports.MAX_FILE_BYTES", 100)

    response = inspect()

    assert response.status_code == 413
    assert "tamaño" in response.json()["detail"]


# --- Permisos ------------------------------------------------------------------

@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_only_roles_that_import_can_inspect(db, dev_user, company, inspect, role):
    db.get(CompanyMembership, (company.id, dev_user.id)).role = role
    db.flush()

    assert inspect().status_code == 403


def test_a_damaged_excel_is_explained(inspect, tmp_path):
    # Un ZIP correcto con el XML de dentro cortado: antes, un error 500.
    path, damaged = tmp_path / "ventas.xlsx", tmp_path / "rota.xlsx"
    book = openpyxl.Workbook()
    book.active.append(["Fecha", "Importe"])
    book.save(path)
    with zipfile.ZipFile(path) as good, zipfile.ZipFile(damaged, "w") as bad:
        for name in good.namelist():
            bad.writestr(name, good.read(name)[:40] if name == "xl/workbook.xml" else good.read(name))

    response = inspect(damaged.read_bytes(), "ventas.xlsx")

    assert response.status_code == 422, response.text
    assert "está dañado" in response.json()["detail"]
