"""«He olvidado mi contraseña» por la API (D60)."""

import logging
import re

import pytest

from app.services import auth, mail

pytestmark = pytest.mark.db

OLD, NEW = "secreta-de-ana", "nueva-de-ana-1"


@pytest.fixture
def ana(db):
    return auth.create_user(db, email="ana@tienda.example", display_name="Ana", password=OLD)


def forgot(client, email="ana@tienda.example"):
    return client.post("/auth/password/forgot", json={"email": email})


def token_in(sent: mail.Mail) -> str:
    return re.search(r"/restablecer#(\S+)", sent.text).group(1)


def test_the_link_arrives_by_mail_and_sets_the_password(client, ana, outbox):
    assert forgot(client).status_code == 202
    [sent] = outbox
    assert sent.to == "ana@tienda.example"

    response = client.post("/auth/password/reset", json={"token": token_in(sent), "password": NEW})

    assert response.status_code == 204, response.text
    login = client.post("/auth/login", json={"email": ana.email, "password": NEW})
    assert login.status_code == 200


def test_the_answer_does_not_reveal_whether_the_account_exists(client, ana, outbox):
    known, unknown = forgot(client), forgot(client, "nadie@x.example")

    assert (known.status_code, known.content) == (unknown.status_code, unknown.content)
    assert [m.to for m in outbox] == ["ana@tienda.example"]


def test_a_failed_delivery_looks_the_same_and_is_logged_without_the_address(client, ana, mailer, caplog):
    mailer.fail = True

    with caplog.at_level(logging.INFO):
        response = forgot(client)

    assert response.status_code == 202
    ours = [r.getMessage() for r in caplog.records if r.name.startswith(("app", "insightflow"))]
    assert any("correo" in m for m in ours)
    assert not any("ana@tienda.example" in m for m in ours)


def test_without_mail_configured_it_says_so_for_any_email(client, ana, no_mail):
    for email in ("ana@tienda.example", "nadie@x.example"):
        response = forgot(client, email)
        assert response.status_code == 503
        assert "administrador" in response.json()["detail"]


def test_an_unknown_link_is_not_found(client):
    response = client.post("/auth/password/reset", json={"token": "inventado", "password": NEW})

    assert response.status_code == 404
    assert response.json() == {"detail": "este enlace no existe, ya se ha usado o ha caducado"}


def test_the_new_password_needs_twelve_characters(client):
    response = client.post("/auth/password/reset", json={"token": "x", "password": "once-letras"})
    assert response.status_code == 422
