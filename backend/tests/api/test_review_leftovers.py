"""Restos de la revisión del código (entrada 87): fechas y perfiles imposibles, y el aviso
de la cookie. Antes respondían con un error 500 o no decían nada."""

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.main import create_app
from app.models import ImportProfile, Role
from app.services.imports.profiles import load_builtin_profile

pytestmark = pytest.mark.db
TPV = load_builtin_profile("tpv_tienda")
CSV = b"Fecha;Importe\n2025-01-01;10\n"


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.OWNER)
    return company


# --- Fechas en los límites del calendario ------------------------------------------------

ANALYSES = [
    ("indicators", {}), ("indicators/evolution", {"granularity": "month"}),
    ("rfm", {}), ("rfm/customers", {"currency": "EUR"}),
    ("rfm/distribution", {"currency": "EUR"}), ("segments", {"currency": "EUR"}),
    ("countries", {}), ("regions", {}), ("categories", {}),
    ("products", {"currency": "EUR"}), ("products/summary", {}),
    ("new-customers", {}), ("new-customers/evolution", {"currency": "EUR", "granularity": "month"}),
]


@pytest.mark.parametrize(("path", "extra"), ANALYSES)
@pytest.mark.parametrize("period", [("9999-12-01", "9999-12-31"), ("0001-01-01", "0001-01-31")])
def test_a_period_at_the_edge_of_the_calendar_is_explained(client, company, path, extra, period):
    response = client.get(f"/companies/{company.id}/{path}",
                          params={"date_from": period[0], "date_to": period[1], **extra})

    assert response.status_code == 422, (path, response.text)
    assert "0002" in response.json()["detail"]


def test_a_period_without_room_for_the_previous_one_has_no_comparison(client, company, make_batch,
                                                                      make_line, confirm_all):
    company.timezone = "UTC"      # En el año 1000, Madrid tiene un desfase que no se puede calcular.
    make_line(make_batch(company), row=2)
    confirm_all(company)

    response = client.get(f"/companies/{company.id}/indicators",
                          params={"date_from": "1000-01-01", "date_to": "3000-12-31"})

    assert response.status_code == 200, response.text
    assert response.json()["previous"] is None
    assert response.json()["comparison_unavailable_reason"]


@pytest.fixture
def confirm_all(db):
    from datetime import datetime, timezone

    from app.models import BatchStatus, ImportBatch

    def confirm(company):
        for batch in db.query(ImportBatch).filter_by(company_id=company.id):
            batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
        db.flush()
    return confirm


# --- Perfiles y opciones de lectura imposibles ---------------------------------------------

BAD_READING = [("encoding", "base64"), ("encoding", "rot13"), ("encoding", "undefined"),
               ("encoding", "a\0b"), ("csv_delimiter", '"'), ("csv_delimiter", "\n"),
               ("csv_delimiter", "\r"), ("csv_delimiter", "\0")]


@pytest.mark.parametrize(("field", "value"), BAD_READING)
def test_a_profile_that_could_never_read_a_file_is_not_saved(client, company, field, value):
    response = client.post(f"/companies/{company.id}/profiles",
                           json=TPV.model_dump(mode="json") | {field: value})

    assert response.status_code == 422, response.text


@pytest.mark.parametrize(("field", "value"), BAD_READING)
def test_impossible_reading_options_are_explained(client, company, field, value):
    response = client.post(f"/companies/{company.id}/imports/inspect", data={field: value},
                           files={"file": ("ventas.csv", CSV, "text/csv")})

    assert response.status_code == 422, response.text


@pytest.fixture
def broken_profile(db, company):
    """Uno guardado antes de que se comprobara."""
    row = ImportProfile(company_id=company.id, name="Roto",
                        definition=TPV.model_dump(mode="json") | {"encoding": "base64"})
    db.add(row)
    db.flush()
    return row


def test_a_broken_stored_profile_does_not_stop_the_wizard(client, company, broken_profile):
    response = client.post(f"/companies/{company.id}/imports/inspect",
                           files={"file": ("ventas.csv", CSV, "text/csv")})

    assert response.status_code == 200, response.text
    (fit,) = response.json()["profiles"]
    assert (fit["name"], fit["fits"]) == ("Roto", False)
    assert "no es válido" in fit["problem"]


def test_importing_with_a_broken_stored_profile_is_explained(client, company, broken_profile):
    response = client.post(f"/companies/{company.id}/imports",
                           data={"profile_id": str(broken_profile.id)},
                           files={"file": ("ventas.csv", CSV, "text/csv")})

    assert response.status_code == 409, response.text
    assert "no es válido" in response.json()["detail"]


def test_a_broken_stored_profile_can_be_archived_and_restored(client, company, broken_profile):
    url = f"/companies/{company.id}/profiles/{broken_profile.id}"

    archived, restored = client.post(f"{url}/archive"), client.post(f"{url}/restore")

    assert (archived.status_code, restored.status_code) == (200, 200), archived.text
    assert archived.json()["archived_at"] and restored.json()["archived_at"] is None


def test_opening_a_broken_stored_profile_is_explained(client, company, broken_profile):
    response = client.get(f"/companies/{company.id}/profiles/{broken_profile.id}")

    assert response.status_code == 409, response.text
    assert "no es válido" in response.json()["detail"]


# --- El carácter nulo, que PostgreSQL no admite ----------------------------------------------

@pytest.mark.parametrize(("method", "path", "sent"), [
    ("POST", "/auth/login", {"json": {"email": "a\x00b@x.example", "password": "x"}}),
    ("GET", "/companies/{id}/products", {"params": {
        "currency": "EUR", "date_from": "2026-03-01", "date_to": "2026-03-31", "country": "a\x00b"}}),
    ("PATCH", "/companies/{id}", {"json": {"name": "Tienda\x00"}}),
    ("POST", "/companies/{id}/profiles", {"json": TPV.model_dump(mode="json") | {"name": "a\x00"}}),
    # Dentro de un JSON lo rechaza PostgreSQL, y no psycopg.
    ("POST", "/companies/{id}/profiles", {"json": TPV.model_dump(mode="json") | {"notes": "a\x00"}}),
], ids=["login", "filtro", "nombre", "perfil", "dentro-del-json"])
def test_a_null_character_in_a_text_is_explained(client, company, method, path, sent):
    response = client.request(method, path.format(id=company.id), **sent)

    assert response.status_code == 422, response.text
    assert "carácter nulo" in response.json()["detail"]


def test_any_other_database_error_is_still_an_internal_error(client, dev_user, monkeypatch):
    def too_big(session, **_):
        session.execute(text("SELECT 99999999999::int"))

    monkeypatch.setattr("app.services.companies.list_user_companies", too_big)
    client._transport.raise_server_exceptions = False

    assert client.get("/companies").status_code == 500


# --- La cookie de sesión sin HTTPS -----------------------------------------------------------

@pytest.mark.parametrize("secure", [False, True])
def test_the_api_warns_at_startup_if_the_cookie_travels_without_https(monkeypatch, caplog, secure):
    monkeypatch.setattr(get_settings(), "cookie_secure", secure)
    app = create_app()

    with caplog.at_level(logging.WARNING), TestClient(app):
        pass

    assert any("COOKIE_SECURE" in record.getMessage() for record in caplog.records) is not secure
