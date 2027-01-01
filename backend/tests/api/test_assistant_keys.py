"""Claves para preguntar desde un asistente de IA (D109): quién las crea y cuándo valen."""

import hashlib
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import ActivityLog, AssistantKey, CompanyMembership, Role
from app.services.auth import hash_password

from .conftest import DEV_PASSWORD
from .test_api_keys import create_key as create_upload_key
from .test_api_keys import TEMPLATE
from .test_isolation import EXAMPLE_CSV, PUBLIC_ROUTES

pytestmark = pytest.mark.db


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company("Tienda")
    join(dev_user, company, Role.OWNER)
    db.commit()
    return company


def create(client, company, **data):
    response = client.post(f"/companies/{company.id}/assistant-keys", json={"name": "Claude"} | data)
    assert response.status_code == 201, response.text
    return response.json()


def ping(client, token):
    """Como lo hace un asistente: con la clave y sin sesión."""
    client.cookies.clear()
    return client.post("/mcp", headers={"Authorization": f"Bearer {token}"},
                       json={"jsonrpc": "2.0", "id": 1, "method": "ping"})


def login(client, email=None, password=DEV_PASSWORD):
    response = client.post("/auth/login", json={"email": email or get_settings().dev_user_email,
                                                "password": password})
    assert response.status_code == 200, response.text


def test_the_key_is_shown_once_and_only_its_hash_is_kept(client, db, company):
    created = create(client, company)

    assert created["key"].startswith("ifa_") and len(created["key"]) > 40
    assert created["include_customers"] is False       # El segundo interruptor nace apagado.
    stored = db.scalar(select(AssistantKey))
    assert stored.token_hash == hashlib.sha256(created["key"].encode()).hexdigest()
    listed = client.get(f"/companies/{company.id}/assistant-keys")
    assert created["key"] not in listed.text and stored.token_hash not in listed.text
    assert listed.json()[0]["status"] == "active" and listed.json()[0]["last_used_at"] is None


def test_a_use_is_noted_and_revoking_stops_it_at_once(client, company):
    created = create(client, company)
    assert ping(client, created["key"]).json() == {"jsonrpc": "2.0", "id": 1, "result": {}}

    login(client)
    url = f"/companies/{company.id}/assistant-keys"
    assert client.get(url).json()[0]["last_used_at"] is not None
    assert client.delete(f"{url}/{created['id']}").status_code == 204

    assert client.get(url).json()[0]["status"] == "revoked"
    response = ping(client, created["key"])
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("role", [Role.ADMIN, Role.ANALYST, Role.READER])
def test_only_the_owner_manages_them(client, db, company, role):
    created = create(client, company)
    db.scalar(select(CompanyMembership)).role = role
    db.commit()
    url = f"/companies/{company.id}/assistant-keys"

    assert client.get(url).status_code == 403
    assert client.post(url, json={"name": "Otra"}).status_code == 403
    assert client.delete(f"{url}/{created['id']}").status_code == 403
    assert "manage_assistants" not in client.get(f"/companies/{company.id}").json()["permissions"]


@pytest.mark.parametrize("case", ["unknown", "none", "no longer owner", "removed", "account deleted",
                                  "company closed", "shared account"])
def test_a_key_stops_with_its_owner_and_its_company(client, db, dev_user, company, monkeypatch, case):
    token = create(client, company)["key"]
    membership = db.scalar(select(CompanyMembership))
    if case == "unknown":
        token = "ifa_" + "x" * 43
    elif case == "none":
        token = ""
    elif case == "no longer owner":
        membership.role = Role.ADMIN
    elif case == "removed":
        db.delete(membership)
    elif case == "account deleted":
        db.scalar(select(AssistantKey)).created_by = None
    elif case == "company closed":
        response = client.post(f"/companies/{company.id}/deletion",
                               json={"password": DEV_PASSWORD, "name": company.name})
        assert response.status_code == 202, response.text
    else:
        monkeypatch.setattr(get_settings(), "shared_account_email", dev_user.email)
    db.commit()

    response = ping(client, token)

    assert response.status_code == 401
    assert response.json() == {"detail": "La clave no es válida. El propietario de la empresa puede "
                                         "crear otra en «Ajustes»."}


def test_deleting_the_company_deletes_its_keys(client, db, company):
    create(client, company)
    db.delete(company)
    db.flush()

    assert db.scalar(select(AssistantKey)) is None


def test_a_key_without_effect_says_so(client, db, make_user, join, company):
    create(client, company)
    other = make_user("otra@example.com")
    other.password_hash = hash_password(DEV_PASSWORD)
    db.scalar(select(CompanyMembership)).role = Role.ADMIN
    join(other, company, Role.OWNER)
    db.commit()
    login(client, other.email)

    listed = client.get(f"/companies/{company.id}/assistant-keys").json()

    assert [key["status"] for key in listed] == ["without_owner"]


def test_after_the_trial_it_still_reads_and_can_be_revoked_but_no_more_are_created(client, db, company):
    created = create(client, company)
    company.trial_ends_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()
    url = f"/companies/{company.id}/assistant-keys"

    response = client.post(url, json={"name": "Otra"})
    assert response.status_code == 403 and "prueba" in response.json()["detail"]
    assert ping(client, created["key"]).status_code == 200
    login(client)
    assert client.delete(f"{url}/{created['id']}").status_code == 204


def test_no_other_route_accepts_it_and_an_upload_key_does_not_ask(client, db, company):
    created = create(client, company)
    profile = client.post(f"/companies/{company.id}/profiles", json=TEMPLATE | {"name": "Caja"}).json()
    upload = create_upload_key(client, company, profile)
    client.cookies.clear()
    ids = dict.fromkeys(("batch_id", "user_id", "invitation_id", "view_id", "note_id", "snapshot_id",
                         "merge_id", "connection_id"), company.id)
    ids |= {"company_id": company.id, "profile_id": profile["id"], "key_id": created["id"]}
    headers = {"Authorization": f"Bearer {created['key']}"}
    checked = 0

    for path, operations in client.get("/openapi.json").json()["paths"].items():
        for method in operations:
            if (method.upper(), path) in PUBLIC_ROUTES:
                continue
            response = client.request(method, path.format_map(ids), headers=headers,
                                      params={"currency": "EUR"})
            assert response.status_code == 401, f"{method} {path}: {response.status_code}"
            checked += 1
    assert checked > 80
    response = client.post(f"/companies/{company.id}/imports", headers=headers,
                           data={"profile_id": profile["id"]},
                           files={"file": ("ventas.csv", EXAMPLE_CSV, "text/csv")})
    assert response.status_code == 401

    assert ping(client, upload["key"]).status_code == 401


def test_the_log_says_if_it_includes_customers(client, db, company):
    create(client, company, name="Sin clientes")
    created = create(client, company, name="Con clientes", include_customers=True)
    client.delete(f"/companies/{company.id}/assistant-keys/{created['id']}")

    entries = db.execute(select(ActivityLog.action, ActivityLog.target, ActivityLog.detail)
                         .where(ActivityLog.action.startswith("assistant_key"))
                         .order_by(ActivityLog.id)).all()

    assert [tuple(entry) for entry in entries] == [
        ("assistant_key.created", "Sin clientes", ""),
        ("assistant_key.created", "Con clientes", "customers"),
        ("assistant_key.revoked", "Con clientes", "")]
