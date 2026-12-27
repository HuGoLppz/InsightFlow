"""La cuenta compartida de una demo pública solo puede consultar (D66)."""

import pytest

from app.core.config import get_settings
from app.models import Role
from app.services import auth

pytestmark = pytest.mark.db

DEMO = {"email": "demo@tienda.example", "password": "clave-publica-demo"}


@pytest.fixture
def demo(db, make_company, join, monkeypatch):
    monkeypatch.setattr(get_settings(), "shared_account_email", " Demo@Tienda.example ")
    user = auth.create_user(db, email=DEMO["email"], display_name="Demo", password=DEMO["password"])
    company = make_company("Demostración")
    join(user, company, Role.OWNER)         # Ni siquiera como propietaria puede cambiar nada.
    return company


@pytest.fixture
def visitor(client, demo):
    response = client.post("/auth/login", json=DEMO)
    assert response.status_code == 200
    assert response.json()["shared"] is True
    return client


def test_it_reads(visitor, demo):
    assert visitor.get("/auth/me").json()["shared"] is True
    assert [c["name"] for c in visitor.get("/companies").json()] == ["Demostración"]
    assert visitor.get(f"/companies/{demo.id}/imports").status_code == 200


@pytest.mark.parametrize(("method", "path", "body"), [
    ("PUT", "/auth/language", {"language": "en"}),
    ("POST", "/auth/password", {"current_password": DEMO["password"], "new_password": "otra-clave-larga"}),
    ("POST", "/auth/account/delete", {"password": DEMO["password"]}),
    ("POST", "/companies", {"name": "Mía", "timezone": "Europe/Madrid"}),
    ("DELETE", "/companies/{id}/membership", None),
    ("PATCH", "/companies/{id}", {"name": "Otro nombre"}),
    ("POST", "/companies/{id}/deletion", {"password": DEMO["password"], "name": "Demostración"}),
    ("POST", "/companies/{id}/invitations", {"email": "x@x.example", "role": "owner"}),
])
def test_it_changes_nothing(visitor, demo, outbox, method, path, body):
    response = visitor.request(method, path.format(id=demo.id), json=body)

    assert response.status_code == 403, response.text
    assert "cuenta compartida" in response.json()["detail"]
    assert outbox == []
    assert visitor.post("/auth/login", json=DEMO).status_code == 200
    assert visitor.get(f"/companies/{demo.id}").json()["name"] == "Demostración"


def test_it_can_log_out(visitor):
    assert visitor.post("/auth/logout").status_code == 204
    assert visitor.get("/auth/me").status_code == 401


def test_wrong_passwords_do_not_close_it_for_everyone(client, demo):
    for _ in range(auth.MAX_FAILURES + 1):
        assert client.post("/auth/login", json=DEMO | {"password": "mal"}).status_code == 401
    assert client.post("/auth/login", json=DEMO).status_code == 200


def test_nobody_gets_a_link_to_change_its_password(client, demo, outbox):
    assert client.post("/auth/password/forgot", json={"email": DEMO["email"]}).status_code == 202
    assert outbox == []


def test_the_other_accounts_are_not_shared(client, demo, dev_user):
    assert client.get("/auth/me").json()["shared"] is False
    assert client.post("/companies", json={"name": "Mía", "timezone": "Europe/Madrid"}).status_code == 201
