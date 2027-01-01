"""Claves para subir archivos desde otro programa (D93)."""

import hashlib

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import ImportBatch, Role
from app.models.api_keys import ApiKey
from app.services import trial
from app.services.imports.profiles import load_builtin_profile

from .conftest import DEV_PASSWORD
from .test_isolation import EXAMPLE_CSV, PUBLIC_ROUTES

pytestmark = pytest.mark.db

TEMPLATE = load_builtin_profile("tpv_tienda").model_dump(mode="json")


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company("Tienda")
    join(dev_user, company, Role.OWNER)
    db.commit()
    return company


@pytest.fixture
def profile(client, company):
    response = client.post(f"/companies/{company.id}/profiles", json=TEMPLATE | {"name": "Caja"})
    assert response.status_code == 201, response.text
    return response.json()


def create_key(client, company, profile, name="Ordenador de la tienda"):
    response = client.post(f"/companies/{company.id}/api-keys",
                           json={"name": name, "profile_id": profile["id"]})
    assert response.status_code == 201, response.text
    return response.json()


def send(client, company, token, content=EXAMPLE_CSV, **data):
    """Como lo hace un programa: con la clave y sin sesión."""
    client.cookies.clear()
    return client.post(f"/companies/{company.id}/imports",
                       headers={"Authorization": f"Bearer {token}"}, data=data,
                       files={"file": ("ventas.csv", content, "text/csv")})


def login(client):
    response = client.post("/auth/login", json={"email": get_settings().dev_user_email,
                                                "password": DEV_PASSWORD})
    assert response.status_code == 200, response.text


def test_the_key_is_shown_once_and_only_its_hash_is_kept(client, db, company, profile):
    created = create_key(client, company, profile)

    assert created["key"].startswith("ifk_") and len(created["key"]) > 40
    stored = db.scalar(select(ApiKey))
    assert stored.token_hash == hashlib.sha256(created["key"].encode()).hexdigest()
    listed = client.get(f"/companies/{company.id}/api-keys")
    assert created["key"] not in listed.text and stored.token_hash not in listed.text
    assert listed.json()[0] | {"status": "active", "profile_name": "Caja", "last_used_at": None} == listed.json()[0]


def test_an_upload_with_the_key_waits_for_review_and_says_which_key(client, db, company, profile):
    token = create_key(client, company, profile)["key"]

    response = send(client, company, token)

    assert response.status_code == 202, response.text
    assert response.json()["status"] == "queued"
    assert response.json()["uploaded_with_key"] == "Ordenador de la tienda"
    batch = db.scalar(select(ImportBatch))
    assert str(batch.profile_id) == profile["id"] and batch.uploaded_with_key == "Ordenador de la tienda"
    login(client)
    assert client.get(f"/companies/{company.id}/api-keys").json()[0]["last_used_at"] is not None


KEY_ROUTES = {("POST", "/companies/{company_id}/imports"), ("POST", "/companies/{company_id}/stock/upload")}


def test_no_other_route_accepts_the_key(client, db, company, profile):
    created = create_key(client, company, profile)
    batch = send(client, company, created["key"]).json()
    client.cookies.clear()
    ids = {"company_id": company.id, "profile_id": profile["id"], "batch_id": batch["id"],
           "user_id": company.id, "invitation_id": company.id, "key_id": created["id"], "connection_id": company.id,
           "view_id": company.id, "note_id": company.id, "snapshot_id": company.id, "merge_id": company.id}
    headers = {"Authorization": f"Bearer {created['key']}"}
    checked = 0

    for path, operations in client.get("/openapi.json").json()["paths"].items():
        for method in operations:
            route = (method.upper(), path)
            # Las dos que miran la clave; la de existencias la rechaza (test_stock.py, D140).
            if route in PUBLIC_ROUTES or route in KEY_ROUTES:
                continue
            response = client.request(method, path.format_map(ids), headers=headers,
                                      params={"currency": "EUR"})
            assert response.status_code == 401, f"{route}: {response.status_code} {response.text}"
            checked += 1

    assert checked > 80
    db.expire_all()
    assert db.scalar(select(ImportBatch)).status == "queued"
    assert db.scalar(select(ApiKey)).revoked_at is None


@pytest.mark.parametrize("case", ["unknown", "empty", "revoked", "other_company"])
def test_a_key_that_is_not_valid_here_gets_401(client, db, company, profile, dev_user,
                                               make_company, join, case):
    created = create_key(client, company, profile)
    target, token = company, created["key"]
    if case == "unknown":
        token = "ifk_" + "x" * 43
    elif case == "empty":
        token = ""
    elif case == "revoked":
        assert client.delete(f"/companies/{company.id}/api-keys/{created['id']}").status_code == 204
    else:
        target = make_company("Otra")
        join(dev_user, target, Role.OWNER)
        db.commit()

    response = send(client, target, token)

    assert response.status_code == 401, response.text
    assert db.scalar(select(ImportBatch)) is None


def test_the_key_only_uploads_with_its_profile_and_never_forces_a_duplicate(client, db, company,
                                                                            profile):
    token = create_key(client, company, profile)["key"]
    login(client)
    other = client.post(f"/companies/{company.id}/profiles", json=TEMPLATE | {"name": "Otro"}).json()

    assert send(client, company, token, profile_id=other["id"]).status_code == 403
    assert send(client, company, token, profile_id=profile["id"]).status_code == 202
    assert send(client, company, token).status_code == 409                       # Repetido (D4).
    assert send(client, company, token, allow_duplicate_file="true").status_code == 403
    assert len(db.scalars(select(ImportBatch)).all()) == 1


@pytest.mark.parametrize("change", ["removed", "demoted", "deleted"])
def test_the_key_stops_working_when_its_creator_can_no_longer_manage(client, db, company, profile,
                                                                     dev_user, make_user, join, change):
    token = create_key(client, company, profile)["key"]
    other = make_user("otro@example.com")
    join(other, company, Role.OWNER)
    db.commit()
    if change == "demoted":
        client.patch(f"/companies/{company.id}/members/{dev_user.id}", json={"role": "analyst"})
    elif change == "removed":
        assert client.delete(f"/companies/{company.id}/membership").status_code == 204
    else:
        assert client.post("/auth/account/delete",
                           json={"password": DEV_PASSWORD}).status_code == 204

    assert send(client, company, token).status_code == 401
    assert db.scalar(select(ApiKey)) is not None        # Sigue en la lista, sin efecto.


def test_after_the_trial_the_key_does_not_upload(client, db, company, profile):
    token = create_key(client, company, profile)["key"]
    company.trial_ends_at = trial._now() - trial.LENGTH
    db.commit()

    response = send(client, company, token)

    assert response.status_code == 403 and "prueba" in response.json()["detail"]


@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_only_owners_and_admins_manage_keys(client, db, company, profile, make_user, join, role):
    make_key = create_key(client, company, profile)
    other = make_user("otro@example.com")
    join(other, company, Role.OWNER)
    db.commit()
    client.patch(f"/companies/{company.id}/members/{client.get('/auth/me').json()['id']}",
                 json={"role": role.value})

    assert client.get(f"/companies/{company.id}/api-keys").status_code == 403
    assert client.post(f"/companies/{company.id}/api-keys",
                       json={"name": "x", "profile_id": profile["id"]}).status_code == 403
    assert client.delete(f"/companies/{company.id}/api-keys/{make_key['id']}").status_code == 403


def test_the_shared_account_cannot_create_keys(client, company, profile, monkeypatch):
    monkeypatch.setattr(get_settings(), "shared_account_email", get_settings().dev_user_email)

    response = client.post(f"/companies/{company.id}/api-keys",
                           json={"name": "x", "profile_id": profile["id"]})

    assert response.status_code == 403


def test_deleting_an_unused_profile_takes_its_keys(client, db, company, profile):
    create_key(client, company, profile)

    assert client.delete(f"/companies/{company.id}/profiles/{profile['id']}").status_code == 204
    assert db.scalar(select(ApiKey)) is None
