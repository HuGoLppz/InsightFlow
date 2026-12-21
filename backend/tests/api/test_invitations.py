"""Invitaciones por la API (D44): el propietario invita y la persona acepta."""

import logging

import pytest

from app.api.deps import SESSION_COOKIE
from app.models import CompanyMembership, Invitation, Role
from app.services import auth

pytestmark = pytest.mark.db


@pytest.fixture
def company(make_company):
    return make_company("Tienda")


@pytest.fixture
def owner(dev_user, join, company):
    join(dev_user, company, Role.OWNER)
    return dev_user


def invite(client, company, email="ana@example.com", role="reader"):
    response = client.post(f"/companies/{company.id}/invitations",
                           json={"email": email, "role": role})
    assert response.status_code == 201, response.text
    return response.json()


def as_visitor(client):
    """Quien abre el enlace no tiene sesión."""
    client.cookies.clear()


# --- El propietario --------------------------------------------------------------

def test_the_owner_invites_lists_and_revokes(client, owner, company):
    created = invite(client, company, email="Ana@Example.com", role="admin")

    assert set(created) == {"id", "email", "role", "invited_by_name", "created_at",
                            "expires_at", "expired", "token", "email_status"}
    assert (created["email"], created["role"], created["expired"]) == (
        "ana@example.com", "admin", False)
    assert created["invited_by_name"] == "Usuario de desarrollo"

    listed = client.get(f"/companies/{company.id}/invitations").json()
    assert [i["email"] for i in listed] == ["ana@example.com"]
    assert "token" not in listed[0]        # El enlace se ve una sola vez.

    revoked = client.delete(f"/companies/{company.id}/invitations/{created['id']}")
    assert revoked.status_code == 204
    assert client.get(f"/companies/{company.id}/invitations").json() == []


def test_the_invitation_is_also_sent_by_mail(client, owner, company, outbox):
    created = invite(client, company, role="analyst")

    [sent] = outbox
    assert created["email_status"] == "sent"
    assert sent.to == "ana@example.com"
    assert f"/invitacion#{created['token']}" in sent.text
    assert "Tienda" in sent.subject
    assert "Usuario de desarrollo" in sent.text and "Analista" in sent.text


def test_if_the_mail_fails_the_invitation_and_its_link_still_work(client, owner, company, mailer):
    mailer.fail = True

    created = invite(client, company)

    assert created["email_status"] == "failed"
    as_visitor(client)
    assert client.post("/invitations/info", json={"token": created["token"]}).status_code == 200


def test_without_mail_configured_the_owner_only_gets_the_link(client, owner, company, no_mail):
    created = invite(client, company)

    assert created["email_status"] == "not_configured"
    assert created["token"]


@pytest.mark.parametrize("role", [Role.ADMIN, Role.ANALYST, Role.READER])
def test_only_the_owner_handles_invitations(client, dev_user, join, company, role):
    join(dev_user, company, role)

    responses = [client.post(f"/companies/{company.id}/invitations",
                             json={"email": "ana@example.com", "role": "reader"}),
                 client.get(f"/companies/{company.id}/invitations")]

    for response in responses:
        assert response.status_code == 403
        assert "gestionar los miembros" in response.json()["detail"]


@pytest.mark.parametrize("email", ["", "ana", "ana@", "@example.com", "ana @example.com",
                                   "ana@example", "a" * 250 + "@example.com"])
def test_an_invalid_email_is_rejected(client, owner, company, email):
    response = client.post(f"/companies/{company.id}/invitations",
                           json={"email": email, "role": "reader"})
    assert response.status_code == 422


def test_inviting_a_member_is_a_conflict(client, owner, company):
    response = client.post(f"/companies/{company.id}/invitations",
                           json={"email": owner.email, "role": "reader"})
    assert response.status_code == 409
    assert response.json() == {"detail": "esta persona ya es miembro de la empresa"}


def test_revoking_an_unknown_invitation_is_not_found(client, owner, company):
    response = client.delete(f"/companies/{company.id}/invitations/{company.id}")
    assert response.status_code == 404


# --- Quien abre el enlace ----------------------------------------------------------

def test_the_link_shows_the_company_and_role_without_a_session(client, owner, company):
    token = invite(client, company, role="analyst")["token"]
    as_visitor(client)

    response = client.post("/invitations/info", json={"token": token})

    assert response.status_code == 200, response.text
    assert {k: response.json()[k] for k in ("company_id", "company_name", "email", "role")} == {
        "company_id": str(company.id), "company_name": "Tienda", "email": "ana@example.com",
        "role": "analyst"}


def test_an_unknown_link_is_not_found(client):
    response = client.post("/invitations/info", json={"token": "inventado"})
    assert response.status_code == 404
    assert response.json() == {"detail": "esta invitación no existe, ya se ha usado o ha caducado"}


def test_a_new_person_registers_and_is_logged_in(client, db, owner, company):
    token = invite(client, company, role="analyst")["token"]
    as_visitor(client)

    response = client.post("/invitations/register",
                           json={"token": token, "display_name": "Ana", "password": "la-suya-de-ana"})

    assert response.status_code == 201, response.text
    assert (response.json()["email"], response.json()["display_name"]) == ("ana@example.com", "Ana")
    assert SESSION_COOKIE in response.cookies
    # Con esa sesión ya ve la empresa, con su rol.
    assert client.get(f"/companies/{company.id}").json()["role"] == "analyst"
    assert client.post("/invitations/info", json={"token": token}).status_code == 404


def test_registering_with_an_empty_password_is_rejected(client, owner, company):
    token = invite(client, company)["token"]
    as_visitor(client)

    response = client.post("/invitations/register",
                           json={"token": token, "display_name": "Ana", "password": ""})

    assert response.status_code == 422


def test_registering_an_email_with_an_account_is_a_conflict(client, db, owner, company):
    auth.create_user(db, email="ana@example.com", display_name="Ana", password="la-suya-de-ana")
    token = invite(client, company)["token"]
    as_visitor(client)

    response = client.post("/invitations/register",
                           json={"token": token, "display_name": "Otra", "password": "x-de-doce-letras"})

    assert response.status_code == 409
    assert response.json()["detail"].startswith("ya hay una cuenta con este email")
    assert SESSION_COOKIE not in response.cookies


def test_someone_with_an_account_accepts_and_is_logged_in(client, db, owner, company):
    ana = auth.create_user(db, email="ana@example.com", display_name="Ana", password="la-suya-de-ana")
    token = invite(client, company, role="admin")["token"]
    as_visitor(client)

    response = client.post("/invitations/accept", json={"token": token, "password": "la-suya-de-ana"})

    assert response.status_code == 200, response.text
    assert response.json()["id"] == str(ana.id)
    assert client.get(f"/companies/{company.id}").json()["role"] == "admin"


def test_a_wrong_password_answers_like_the_login(client, db, owner, company):
    auth.create_user(db, email="ana@example.com", display_name="Ana", password="la-suya-de-ana")
    token = invite(client, company)["token"]
    as_visitor(client)

    response = client.post("/invitations/accept", json={"token": token, "password": "otra"})

    assert response.status_code == 401
    assert response.json() == {"detail": "El email o la contraseña no son correctos."}
    db.expire_all()
    assert db.query(CompanyMembership).filter_by(company_id=company.id).count() == 1


def test_the_link_never_reaches_the_request_log(client, owner, company, caplog):
    token = invite(client, company)["token"]
    as_visitor(client)

    with caplog.at_level(logging.INFO):
        client.post("/invitations/info", json={"token": token})
        client.post("/invitations/register",
                    json={"token": token, "display_name": "Ana", "password": "la-suya-de-ana"})

    assert caplog.records
    assert token not in caplog.text


def test_only_the_hash_of_the_link_is_stored(client, db, owner, company):
    token = invite(client, company)["token"]

    db.expire_all()
    [invitation] = db.query(Invitation).all()
    assert invitation.token_hash == auth.digest(token) != token
