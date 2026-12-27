"""La verificación en dos pasos por la API (D95)."""

import logging
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import get_settings
from app.models import Role
from app.services import auth, invitations, totp, two_factor

from .conftest import DEV_PASSWORD

pytestmark = pytest.mark.db

EMAIL, PASSWORD = "ana@tienda.example", "secreta-de-ana"
LOGIN = {"email": EMAIL, "password": PASSWORD}
KEY = Fernet.generate_key().decode()


@pytest.fixture(autouse=True)
def offered(monkeypatch):
    monkeypatch.setattr(get_settings(), "two_factor_key", SecretStr(KEY))


@pytest.fixture
def ana(db):
    return auth.create_user(db, email=EMAIL, display_name="Ana", password=PASSWORD)


@pytest.fixture
def recovery(db, ana) -> list[str]:
    """Ana, con la verificación activada: sus códigos de recuperación."""
    cipher, now = Fernet(KEY), datetime.now(timezone.utc) - timedelta(minutes=5)
    secret = two_factor.begin(db, ana, password=PASSWORD, cipher=cipher, now=now).secret
    return two_factor.enable(db, ana, code=totp.code(secret, totp.step_at(now)), cipher=cipher,
                             keep="", now=now)


def second_step(client, challenge, code):
    return client.post("/auth/login/code", json={"challenge": challenge, "code": code})


def test_from_the_menu_to_the_next_login(client, ana):
    assert client.post("/auth/login", json=LOGIN).json()["two_factor_available"] is True

    setup = client.post("/auth/two-factor/setup", json={"password": PASSWORD})
    assert setup.status_code == 200, setup.text
    assert setup.json()["qr"].startswith("data:image/svg+xml")
    assert setup.headers["cache-control"] == "no-store"
    secret = two_factor.from_readable(setup.json()["secret"])
    step = totp.step_at(datetime.now(timezone.utc))
    enabled = client.post("/auth/two-factor/enable", json={"code": totp.code(secret, step)})
    assert enabled.status_code == 200, enabled.text
    assert enabled.headers["cache-control"] == "no-store"
    codes = enabled.json()["recovery_codes"]
    assert len(codes) == 10
    me = client.get("/auth/me").json()          # La sesión con la que se activa sigue abierta.
    assert (me["two_factor_enabled"], me["recovery_codes_left"]) == (True, 10)

    client.post("/auth/logout")
    first = client.post("/auth/login", json=LOGIN)
    assert first.status_code == 202
    assert set(first.json()) == {"challenge"}           # Ni el nombre: aún no ha entrado.
    assert "set-cookie" not in first.headers
    assert client.get("/auth/me").status_code == 401

    second = second_step(client, first.json()["challenge"], codes[0])
    assert second.status_code == 200, second.text
    assert second.json()["recovery_codes_left"] == 9
    assert client.get("/auth/me").json()["email"] == EMAIL


def test_a_wrong_password_answers_the_same_with_or_without_it(client, db, ana, recovery):
    auth.create_user(db, email="bea@tienda.example", display_name="Bea", password=PASSWORD)
    answers = [client.post("/auth/login", json={"email": email, "password": "no-es-esta"})
               for email in (EMAIL, "bea@tienda.example", "nadie@x.example")]
    assert {(r.status_code, r.text) for r in answers} == {(401, answers[0].text)}


def test_a_wrong_code_is_a_401_and_an_old_step_a_404(client, ana, recovery):
    challenge = client.post("/auth/login", json=LOGIN).json()["challenge"]
    wrong = second_step(client, challenge, "000000")
    assert wrong.status_code == 401 and "código" in wrong.json()["detail"]
    assert second_step(client, "inventado", "000000").status_code == 404
    assert client.get("/auth/me").status_code == 401


def test_wrong_codes_count_for_the_limit_by_address(client, ana, recovery, monkeypatch):
    client.app.state.login_throttle.max_failures = 2
    challenge = client.post("/auth/login", json=LOGIN).json()["challenge"]
    assert [second_step(client, challenge, "000000").status_code for _ in range(3)] == [401, 401, 429]


def test_the_code_is_not_written_in_the_logs(client, ana, recovery, caplog):
    challenge = client.post("/auth/login", json=LOGIN).json()["challenge"]
    with caplog.at_level(logging.DEBUG):
        second_step(client, challenge, recovery[0])
    assert recovery[0] not in caplog.text and challenge not in caplog.text


def test_accepting_an_invitation_goes_through_the_second_step(client, db, ana, recovery, make_company,
                                                              access_to):
    company = make_company("Tienda Norte")
    token = invitations.create_invitation(db, access=access_to(company), email=EMAIL,
                                          role=Role.READER).token
    first = client.post("/invitations/accept", json={"token": token, "password": PASSWORD})
    assert first.status_code == 202 and "set-cookie" not in first.headers

    assert second_step(client, first.json()["challenge"], recovery[0]).status_code == 200
    assert [c["name"] for c in client.get("/companies").json()] == ["Tienda Norte"]


def test_it_is_turned_off_with_the_password(client, ana, recovery):
    challenge = client.post("/auth/login", json=LOGIN).json()["challenge"]
    second_step(client, challenge, recovery[0])
    wrong = client.post("/auth/two-factor/disable", json={"password": "no-es-esta"})
    assert wrong.status_code == 400
    assert client.post("/auth/two-factor/disable", json={"password": PASSWORD}).status_code == 204
    assert client.get("/auth/me").json()["two_factor_enabled"] is False
    assert client.post("/auth/login", json=LOGIN).status_code == 200


def test_without_the_key_it_is_not_offered(client, dev_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "two_factor_key", None)
    assert client.get("/auth/me").json()["two_factor_available"] is False
    response = client.post("/auth/two-factor/setup", json={"password": DEV_PASSWORD})
    assert response.status_code == 503
    assert "administrador" in response.json()["detail"]


def test_without_the_key_whoever_has_it_on_is_told_what_to_do(client, ana, recovery, monkeypatch):
    monkeypatch.setattr(get_settings(), "two_factor_key", None)
    challenge = client.post("/auth/login", json=LOGIN).json()["challenge"]
    assert second_step(client, challenge, "123456").status_code == 503
    assert second_step(client, challenge, recovery[0]).status_code == 200


def test_the_shared_account_cannot_turn_it_on(client, ana, monkeypatch):
    monkeypatch.setattr(get_settings(), "shared_account_email", EMAIL)      # D66
    assert client.post("/auth/login", json=LOGIN).json()["two_factor_available"] is False
    assert client.post("/auth/two-factor/setup", json={"password": PASSWORD}).status_code == 403
    assert client.post("/auth/two-factor/enable", json={"code": "000000"}).status_code == 403


def test_each_browser_does_its_own_second_step(client, ana, recovery):
    with TestClient(client.app) as other:
        mine = client.post("/auth/login", json=LOGIN).json()["challenge"]
        theirs = other.post("/auth/login", json=LOGIN).json()["challenge"]
        assert second_step(client, mine, recovery[0]).status_code == 200
        assert other.get("/auth/me").status_code == 401
        assert second_step(other, theirs, recovery[1]).status_code == 200
