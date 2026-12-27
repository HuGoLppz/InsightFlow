"""Endpoints de login, sesión y contraseña (Etapa 6, D33 y T33)."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.services import auth

pytestmark = pytest.mark.db

COOKIE = "insightflow_session"


@pytest.fixture
def ana(db):
    return auth.create_user(db, email="ana@tienda.example", display_name="Ana", password="secreta-de-ana")


def log_in(client, email="ana@tienda.example", password="secreta-de-ana"):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_login_opens_a_session_in_an_httponly_cookie(client, ana):
    response = log_in(client)

    assert response.status_code == 200
    assert response.json() == {"id": str(ana.id), "email": "ana@tienda.example", "display_name": "Ana",
                               "shared": False, "two_factor_available": False,
                               "two_factor_enabled": False, "recovery_codes_left": 0, "trial": None,
                               "language": None}
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE}=")
    for flag in ("HttpOnly", "Path=/", "SameSite=lax"):
        assert flag.lower() in cookie.lower()
    assert "secure" not in cookie.lower()            # En local, sin HTTPS (COOKIE_SECURE=false).
    assert client.get("/auth/me").json()["email"] == "ana@tienda.example"


def test_the_cookie_is_secure_when_configured(client, ana, monkeypatch):
    monkeypatch.setattr(get_settings(), "cookie_secure", True)

    assert "secure" in log_in(client).headers["set-cookie"].lower()


@pytest.mark.parametrize("email, password", [("ana@tienda.example", "mal"), ("nadie@x.example", "secreta-de-ana")],
                         ids=["contraseña", "email"])
def test_a_failed_login_is_401_with_the_same_message_and_no_cookie(client, ana, email, password):
    response = log_in(client, email, password)

    assert response.status_code == 401
    assert response.json() == {"detail": "El email o la contraseña no son correctos."}
    assert "set-cookie" not in response.headers


def test_a_login_without_fields_is_a_validation_error(client):
    assert client.post("/auth/login", json={"email": "ana@tienda.example"}).status_code == 422


def test_without_a_session_me_is_401(client):
    response = client.get("/auth/me")

    assert response.status_code == 401
    assert response.json() == {"detail": "Inicia sesión para continuar."}


def test_a_made_up_cookie_is_401(client, ana):
    client.cookies.set(COOKIE, "inventada")

    assert client.get("/auth/me").status_code == 401


def test_logout_closes_this_session_and_removes_the_cookie(client, ana):
    log_in(client)
    token = client.cookies.get(COOKIE)

    response = client.post("/auth/logout")

    assert response.status_code == 204
    assert f'{COOKIE}=""' in response.headers["set-cookie"] or "max-age=0" in response.headers["set-cookie"].lower()
    client.cookies.set(COOKIE, token)                # Aunque alguien la conservara, ya no vale.
    assert client.get("/auth/me").status_code == 401


def test_logout_without_a_session_is_fine(client):
    assert client.post("/auth/logout").status_code == 204


def test_another_browser_keeps_its_session_after_logout(client, ana):
    with TestClient(client.app) as other:
        other.post("/auth/login", json={"email": "ana@tienda.example", "password": "secreta-de-ana"})
        log_in(client)

        client.post("/auth/logout")

        assert other.get("/auth/me").status_code == 200


def test_changing_the_password_needs_the_current_one(client, ana):
    log_in(client)

    response = client.post("/auth/password", json={"current_password": "mal", "new_password": "nueva-de-ana-1"})

    assert response.status_code == 400
    assert response.json() == {"detail": "La contraseña actual no es correcta."}


def test_after_five_wrong_passwords_the_api_says_to_wait(client, ana):
    log_in(client)
    change = {"current_password": "mal", "new_password": "nueva-de-ana-1"}
    for _ in range(5):
        client.post("/auth/password", json=change)

    response = client.post("/auth/password", json=change | {"current_password": "secreta-de-ana"})

    assert response.status_code == 400
    assert "espera 15 minutos" in response.json()["detail"]
    assert client.get("/auth/me").status_code == 200        # La sesión sigue abierta.


def test_changing_the_password_keeps_this_session_and_closes_the_others(client, ana):
    with TestClient(client.app) as other:
        other.post("/auth/login", json={"email": "ana@tienda.example", "password": "secreta-de-ana"})
        log_in(client)

        response = client.post("/auth/password", json={"current_password": "secreta-de-ana", "new_password": "nueva-de-ana-1"})

        assert response.status_code == 204
        assert client.get("/auth/me").status_code == 200
        assert other.get("/auth/me").status_code == 401
    client.post("/auth/logout")
    assert log_in(client, password="nueva-de-ana-1").status_code == 200


def test_the_new_password_cannot_be_empty(client, ana):
    log_in(client)

    response = client.post("/auth/password", json={"current_password": "secreta-de-ana", "new_password": ""})

    assert response.status_code == 422


def test_changing_the_password_needs_a_session(client, ana):
    response = client.post("/auth/password", json={"current_password": "secreta-de-ana", "new_password": "nueva-de-ana-1"})

    assert response.status_code == 401


def test_the_new_password_needs_twelve_characters(client, ana):
    log_in(client)

    response = client.post("/auth/password", json={"current_password": "secreta-de-ana",
                                                   "new_password": "once-letras"})

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == (
        "Contraseña nueva: tiene que tener al menos 12 caracteres.")
