"""Endpoints de importación (tarea 3.5, T9, D20, D23)."""

import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.core.config import get_settings
from app.models import CompanyMembership, Role
from app.services.imports.profiles import load_builtin_profile
from app.worker import work_once

pytestmark = pytest.mark.db

EXAMPLES = Path(__file__).resolve().parents[2] / "sample-data" / "examples"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"
TPV_ROWS, TPV_VALID_LINES = 16, 9


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.OWNER)
    return company


@pytest.fixture
def profile_id(client, company):
    """Perfil de la empresa creado a partir de la plantilla del TPV."""
    definition = load_builtin_profile("tpv_tienda").model_dump(mode="json")
    return client.post(f"/companies/{company.id}/profiles", json=definition).json()["id"]


def imports_url(company, batch_id=None, action=None) -> str:
    url = f"/companies/{company.id}/imports"
    if batch_id is not None:
        url += f"/{batch_id}"
    if action is not None:
        url += f"/{action}"
    return url


@pytest.fixture
def upload(client, company, profile_id):
    def send(content: bytes = TPV_CASES.read_bytes(), filename: str = "ventas_diciembre.csv",
             profile=None, target=None, **form):
        data = {"profile_id": str(profile or profile_id)} | {k: str(v).lower() for k, v in form.items()}
        return client.post(imports_url(target or company), data=data,
                           files={"file": (filename, content, "text/csv")})
    return send


@pytest.fixture
def run_worker(db, storage):
    def run():
        while work_once(db, storage=storage) is not None:
            pass
        db.expire_all()
    return run


@pytest.fixture
def reviewed(upload, run_worker):
    """Una carga subida y procesada: pendiente de revisar."""
    def make(**kwargs):
        batch = upload(**kwargs).json()
        run_worker()
        return batch["id"]
    return make


# --- Subir -------------------------------------------------------------------

def test_uploading_answers_at_once_with_the_batch_queued(client, company, upload, profile_id, storage):
    response = upload()

    assert response.status_code == 202
    batch = response.json()
    assert batch["status"] == "queued"
    assert batch["source_filename"] == "ventas_diciembre.csv"
    assert batch["profile_id"] == profile_id
    assert batch["summary"] is None
    stored = storage / str(company.id) / batch["id"] / "original.csv"
    assert stored.read_bytes() == TPV_CASES.read_bytes()


def test_only_csv_and_excel_files_are_accepted(upload, storage):
    response = upload(filename="ventas.txt")
    assert response.status_code == 422
    assert ".csv" in response.json()["detail"]
    assert not storage.exists()


def test_a_file_over_the_size_limit_is_refused(upload, storage, monkeypatch):
    monkeypatch.setattr("app.api.imports.MAX_FILE_BYTES", 100)
    response = upload()
    assert response.status_code == 413
    assert "tamaño" in response.json()["detail"]
    assert not any(storage.rglob("*.*")) if storage.exists() else True


def test_the_profile_must_belong_to_the_company(client, dev_user, company, upload, make_company, join):
    other = make_company("Tienda Norte")
    join(dev_user, other)
    definition = load_builtin_profile("tpv_tienda").model_dump(mode="json")
    foreign_profile = client.post(f"/companies/{other.id}/profiles", json=definition).json()["id"]

    for profile in (foreign_profile, uuid.uuid7()):
        response = upload(profile=profile)
        assert response.status_code == 404
        assert response.json()["detail"] == "Perfil no encontrado"


def test_uploading_the_same_file_again_is_a_conflict_that_names_the_previous_batch(upload):
    first = upload().json()

    response = upload(filename="otro_nombre.csv")

    assert response.status_code == 409
    assert response.json()["previous_batch_id"] == first["id"]
    assert "ya se importó" in response.json()["detail"]


def test_the_repeated_file_message_uses_the_company_time_and_no_internal_id(upload):
    # Revisión de la experiencia (entrada 47): la hora de la empresa, no UTC, y sin el
    # identificador de la carga, que el frontend enlaza con previous_batch_id.
    first = upload().json()

    detail = upload(filename="otro_nombre.csv").json()["detail"]

    created = datetime.fromisoformat(first["created_at"]).astimezone(ZoneInfo("Europe/Madrid"))
    assert detail == (f"Este archivo ya se importó el {created:%d/%m/%Y} a las {created:%H:%M} "
                      f"como «ventas_diciembre.csv». Si quieres importarlo otra vez, confírmalo.")


def test_a_repeated_file_is_accepted_when_explicitly_confirmed(upload):
    upload()
    assert upload(allow_duplicate_file=True).status_code == 202


# --- Estado, historial e incidencias ------------------------------------------

def test_once_processed_the_batch_waits_for_review_with_its_summary(client, company, reviewed):
    batch_id = reviewed()

    batch = client.get(imports_url(company, batch_id)).json()

    assert batch["status"] == "pending_review"
    assert batch["summary"]["rows_read"] == TPV_ROWS
    assert batch["summary"]["rows_imported"] == TPV_VALID_LINES
    # El nombre del resumen es el que subió el usuario, no el de la copia guardada.
    assert batch["summary"]["file_name"] == "ventas_diciembre.csv"


def test_the_history_lists_the_newest_batch_first(client, company, upload):
    first = upload().json()
    second = upload(content=TPV_CASES.read_bytes() + b"\n", filename="segunda.csv").json()

    history = client.get(imports_url(company)).json()

    assert [b["id"] for b in history["items"]] == [second["id"], first["id"]]
    assert history["next_cursor"] is None


def test_the_history_is_paginated_with_a_cursor(client, company, upload):
    ids = [upload(content=TPV_CASES.read_bytes() + b"\n" * n, filename=f"v{n}.csv").json()["id"]
           for n in range(3)]

    first = client.get(imports_url(company), params={"limit": 2}).json()
    second = client.get(imports_url(company),
                        params={"limit": 2, "cursor": first["next_cursor"]}).json()

    assert [b["id"] for b in first["items"] + second["items"]] == ids[::-1]
    assert second["next_cursor"] is None


def test_issues_are_paginated_and_can_be_filtered_by_level(client, company, reviewed):
    batch_id = reviewed()
    url = imports_url(company, batch_id, "issues")

    everything = client.get(url, params={"limit": 500}).json()
    first = client.get(url, params={"limit": 2}).json()
    second = client.get(url, params={"limit": 2, "cursor": first["next_cursor"]}).json()
    errors = client.get(url, params={"level": "error", "limit": 500}).json()

    assert everything["total"] == len(everything["items"]) > 3
    assert everything["next_cursor"] is None
    assert second["total"] == everything["total"]
    assert first["items"] + second["items"] == everything["items"][:4]
    assert errors["total"] == len(errors["items"]) > 0
    assert {i["level"] for i in errors["items"]} == {"error"}


def test_a_broken_cursor_is_a_validation_error(client, company, reviewed):
    batch_id = reviewed()
    for url in (imports_url(company), imports_url(company, batch_id, "issues")):
        response = client.get(url, params={"cursor": "inventado"})
        assert response.status_code == 422
        assert "cursor" in response.json()["detail"]


def test_the_page_size_is_limited(client, company, reviewed):
    batch_id = reviewed()
    response = client.get(imports_url(company, batch_id, "issues"), params={"limit": 10_000})
    assert response.status_code == 422


# --- Confirmar, descartar y revertir ------------------------------------------

def test_a_reviewed_batch_is_confirmed_and_can_then_be_reverted(client, company, reviewed):
    batch_id = reviewed()

    confirmed = client.post(imports_url(company, batch_id, "confirm"))
    reverted = client.post(imports_url(company, batch_id, "revert"))

    assert (confirmed.status_code, confirmed.json()["status"]) == (200, "confirmed")
    assert (reverted.status_code, reverted.json()["status"]) == (200, "reverted")
    assert reverted.json()["confirmed_at"] is not None


def test_a_reviewed_batch_can_be_discarded(client, db, company, reviewed, storage):
    batch_id = reviewed()

    response = client.post(imports_url(company, batch_id, "discard"))

    assert response.json()["status"] == "discarded"
    assert response.json()["purged_at"] is None                 # Lo borra el trabajador.
    assert (storage / str(company.id) / batch_id).exists()
    while work_once(db, storage=storage) is not None:
        pass
    assert not (storage / str(company.id) / batch_id).exists()
    assert client.get(imports_url(company, batch_id)).json()["purged_at"] is not None


def test_a_batch_in_the_wrong_state_is_a_conflict(client, company, upload):
    batch_id = upload().json()["id"]

    response = client.post(imports_url(company, batch_id, "confirm"))

    assert response.status_code == 409
    assert "en cola" in response.json()["detail"]


def test_a_failed_batch_shows_why(client, company, upload, run_worker):
    batch_id = upload(content="esto no es un csv del TPV\n".encode()).json()["id"]
    run_worker()

    batch = client.get(imports_url(company, batch_id)).json()

    assert batch["status"] == "failed"
    assert batch["failure_reason"]


# --- Permisos y aislamiento ---------------------------------------------------

@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_viewers_can_follow_batches_but_not_import_or_change_them(
        client, db, dev_user, company, reviewed, upload, role):
    batch_id = reviewed()
    db.get(CompanyMembership, (company.id, dev_user.id)).role = role
    db.flush()

    assert client.get(imports_url(company)).status_code == 200
    assert client.get(imports_url(company, batch_id)).status_code == 200
    assert client.get(imports_url(company, batch_id, "issues")).status_code == 200
    responses = [upload(allow_duplicate_file=True)] + [
        client.post(imports_url(company, batch_id, action)) for action in ("confirm", "discard", "revert")]
    assert {r.status_code for r in responses} == {403}


def test_an_analyst_imports_with_existing_profiles_if_the_company_allows_it(
        client, db, dev_user, company, reviewed, upload, run_worker, profile_id):
    # D47 y D48: importa, confirma y descarta; no revierte ni toca perfiles.
    confirmed = reviewed()
    company.analysts_can_import = True
    db.get(CompanyMembership, (company.id, dev_user.id)).role = Role.ANALYST
    db.flush()

    uploaded = upload(allow_duplicate_file=True)
    assert uploaded.status_code == 202, uploaded.text
    run_worker()
    assert client.post(imports_url(company, uploaded.json()["id"], "discard")).status_code == 200
    assert client.post(imports_url(company, confirmed, "confirm")).status_code == 200

    reverted = client.post(imports_url(company, confirmed, "revert"))
    assert reverted.status_code == 403
    assert reverted.json() == {"detail": "el rol «analyst» no permite revertir cargas en esta empresa"}
    definition = load_builtin_profile("tpv_tienda").model_dump(mode="json")
    assert client.post(f"/companies/{company.id}/profiles", json=definition).status_code == 403
    assert client.put(f"/companies/{company.id}/profiles/{profile_id}", json=definition).status_code == 403


def test_a_batch_of_another_company_is_not_found(client, db, dev_user, company, reviewed, make_company,
                                                 join):
    batch_id = reviewed()
    other = make_company("Tienda Norte")
    join(dev_user, other)        # Miembro de las dos: se pide a través de la que no es su empresa.
    # Las peticiones comparten la sesión del test: un rechazo deshace lo que no esté confirmado.
    db.commit()

    for response in (client.get(imports_url(other, batch_id)),
                     client.get(imports_url(other, batch_id, "issues")),
                     client.post(imports_url(other, batch_id, "confirm")),
                     client.post(imports_url(other, batch_id, "discard")),
                     client.post(imports_url(other, batch_id, "revert"))):
        assert response.status_code == 404
    assert client.get(imports_url(other)).json()["items"] == []


def test_too_many_unfinished_imports_is_429(upload, monkeypatch):
    # D25: como mucho 10 sin terminar de procesar por empresa; aquí, 1 para no subir 11 archivos.
    monkeypatch.setattr(get_settings(), "import_max_unfinished_per_company", 1)
    assert upload().status_code == 202

    response = upload(content=b"otro archivo\n", filename="otro.csv")

    assert response.status_code == 429
    assert "sin terminar de procesar" in response.json()["detail"]
