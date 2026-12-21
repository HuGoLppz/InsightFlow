"""Invitaciones a una empresa con un enlace de un solo uso (D44)."""

import hashlib
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.models import Company, CompanyMembership, Invitation, Role, User
from app.services import auth, invitations
from app.services.access import AccessDenied, require_access
from app.services.errors import Conflict, NotFound

pytestmark = pytest.mark.db

NOW = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
PASSWORD = "una contraseña"


@pytest.fixture
def company(make_company):
    return make_company("Tienda")


@pytest.fixture
def owner(db, company):
    user = auth.create_user(db, email="olga@example.com", display_name="Olga", password="olga-de-la-tienda")
    db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.OWNER))
    db.flush()
    return user


@pytest.fixture
def owner_access(db, owner, company):
    return require_access(db, user_id=owner.id, company_id=company.id)


def invite(db, access, email="ana@example.com", role=Role.ANALYST, now=NOW):
    return invitations.create_invitation(db, access=access, email=email, role=role, now=now)


def stored(db) -> list[Invitation]:
    db.expire_all()
    return list(db.scalars(select(Invitation).order_by(Invitation.email)))


def membership(db, company, user_id) -> CompanyMembership | None:
    db.expire_all()
    return db.get(CompanyMembership, (company.id, user_id))


# --- Crear ----------------------------------------------------------------------

def test_the_owner_invites_and_gets_the_link_once(db, owner, owner_access, company):
    created = invite(db, owner_access, email="  Ana@Example.com ", role=Role.ADMIN)

    [row] = stored(db)
    assert (row.company_id, row.email, row.role, row.invited_by) == (
        company.id, "ana@example.com", Role.ADMIN, owner.id)
    assert row.expires_at == NOW + timedelta(days=7)
    # Del enlace solo se guarda su SHA-256.
    assert len(created.token) >= 43
    assert row.token_hash == hashlib.sha256(created.token.encode()).hexdigest()
    assert (created.invitation.id, created.invitation.email) == (row.id, "ana@example.com")


@pytest.mark.parametrize("role", [Role.ADMIN, Role.ANALYST, Role.READER])
def test_only_the_owner_invites_lists_and_revokes(db, owner_access, company, make_user, role):
    created = invite(db, owner_access)
    user = make_user("bea@example.com")
    db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=role))
    db.flush()
    user_access = require_access(db, user_id=user.id, company_id=company.id)

    with pytest.raises(AccessDenied, match="gestionar los miembros"):
        invite(db, user_access, email="carla@example.com")
    with pytest.raises(AccessDenied, match="gestionar los miembros"):
        invitations.list_invitations(db, access=user_access)
    with pytest.raises(AccessDenied, match="gestionar los miembros"):
        invitations.revoke_invitation(db, access=user_access,
                                      invitation_id=created.invitation.id)
    assert [i.email for i in stored(db)] == ["ana@example.com"]


def test_a_member_cannot_be_invited_again(db, owner_access):
    with pytest.raises(Conflict, match="ya es miembro"):
        invite(db, owner_access, email="OLGA@example.com")
    assert stored(db) == []


def test_inviting_someone_with_an_account_is_not_told_apart(db, owner_access):
    # D44: al invitar no se revela si el email tiene cuenta.
    auth.create_user(db, email="ana@example.com", display_name="Ana", password="x-de-doce-letras")

    created = invite(db, owner_access)

    assert created.invitation.email == "ana@example.com"


def test_inviting_again_replaces_the_link_and_the_role(db, owner_access):
    first = invite(db, owner_access, role=Role.READER)
    second = invite(db, owner_access, role=Role.ADMIN, now=NOW + timedelta(days=3))

    [row] = stored(db)
    assert row.role is Role.ADMIN
    assert row.expires_at == NOW + timedelta(days=10)
    assert invitations.describe(db, second.token, now=NOW + timedelta(days=3)).role is Role.ADMIN
    with pytest.raises(invitations.InvitationNotFound):
        invitations.describe(db, first.token, now=NOW + timedelta(days=3))


# --- Listar y revocar --------------------------------------------------------------

def test_the_list_shows_pending_and_expired_invitations(db, owner_access, make_company):
    invite(db, owner_access, email="bea@example.com", now=NOW - timedelta(days=8))
    invite(db, owner_access, email="ana@example.com", role=Role.READER)
    other = make_company("Otra")
    db.add(Invitation(company_id=other.id, email="ajena@example.com", role=Role.OWNER,
                      token_hash="a" * 64, expires_at=NOW + timedelta(days=1)))
    db.flush()

    listed = invitations.list_invitations(db, access=owner_access, now=NOW)

    assert [(i.email, i.role, i.expired) for i in listed] == [
        ("ana@example.com", Role.READER, False), ("bea@example.com", Role.ANALYST, True)]
    assert listed[0].invited_by_name == "Olga"
    assert listed[0].expires_at == NOW + timedelta(days=7)


def test_the_owner_revokes_an_invitation(db, owner_access):
    created = invite(db, owner_access)

    invitations.revoke_invitation(db, access=owner_access, invitation_id=created.invitation.id)

    assert stored(db) == []
    with pytest.raises(invitations.InvitationNotFound):
        invitations.describe(db, created.token, now=NOW)


def test_an_invitation_of_another_company_cannot_be_revoked(db, owner_access, make_company):
    other = make_company("Otra")
    foreign = Invitation(company_id=other.id, email="ajena@example.com", role=Role.OWNER,
                         token_hash="a" * 64, expires_at=NOW + timedelta(days=1))
    db.add(foreign)
    db.flush()

    for invitation_id in (foreign.id, uuid.uuid7()):
        with pytest.raises(NotFound, match="no existe"):
            invitations.revoke_invitation(db, access=owner_access, invitation_id=invitation_id)
    assert [i.email for i in stored(db)] == ["ajena@example.com"]


# --- Abrir el enlace ----------------------------------------------------------------

def test_the_link_says_which_company_and_role(db, owner_access):
    created = invite(db, owner_access, role=Role.READER)

    info = invitations.describe(db, created.token, now=NOW + timedelta(days=6))

    assert (info.company_name, info.email, info.role) == ("Tienda", "ana@example.com", Role.READER)
    assert info.expires_at == NOW + timedelta(days=7)


@pytest.mark.parametrize("token, days", [("enlace-inventado", 0), (None, 7), (None, 30)])
def test_an_unknown_or_expired_link_gives_one_answer(db, owner_access, token, days):
    created = invite(db, owner_access)

    with pytest.raises(invitations.InvitationNotFound) as error:
        invitations.describe(db, token or created.token, now=NOW + timedelta(days=days))
    assert str(error.value) == "esta invitación no existe, ya se ha usado o ha caducado"


# --- Aceptar sin cuenta: se crea ------------------------------------------------------

def test_a_new_person_creates_the_account_and_joins(db, owner_access, company):
    created = invite(db, owner_access, role=Role.READER)

    result = invitations.register(db, created.token, display_name="  Ana  ", password=PASSWORD,
                                  now=NOW + timedelta(days=1))

    assert (result.user.email, result.user.display_name) == ("ana@example.com", "Ana")
    assert membership(db, company, result.user.id).role is Role.READER
    assert stored(db) == []
    # Queda con la sesión iniciada, y la contraseña es la que ha elegido.
    assert auth.resolve(db, result.token, now=NOW + timedelta(days=1)).id == result.user.id
    assert auth.login(db, email="ana@example.com", password=PASSWORD).user.id == result.user.id


def test_a_link_works_only_once(db, owner_access):
    created = invite(db, owner_access)
    invitations.register(db, created.token, display_name="Ana", password=PASSWORD, now=NOW)

    with pytest.raises(invitations.InvitationNotFound):
        invitations.register(db, created.token, display_name="Otra", password="x-de-doce-letras", now=NOW)


def test_creating_an_account_that_exists_is_refused(db, owner_access, company):
    ana = auth.create_user(db, email="ana@example.com", display_name="Ana", password="la suya de siempre")
    created = invite(db, owner_access)

    with pytest.raises(Conflict, match="ya hay una cuenta con este email"):
        invitations.register(db, created.token, display_name="Intrusa", password="otra-de-doce",
                             now=NOW)
    assert membership(db, company, ana.id) is None
    assert len(stored(db)) == 1
    db.refresh(ana)
    assert ana.display_name == "Ana"


def test_an_expired_link_creates_nothing(db, owner_access):
    created = invite(db, owner_access)

    with pytest.raises(invitations.InvitationNotFound):
        invitations.register(db, created.token, display_name="Ana", password=PASSWORD,
                             now=NOW + timedelta(days=7))
    assert db.scalar(select(User).where(User.email == "ana@example.com")) is None


# --- Aceptar con cuenta: entrando con la contraseña -----------------------------------

def test_someone_with_an_account_joins_with_their_password(db, owner_access, company):
    ana = auth.create_user(db, email="ana@example.com", display_name="Ana", password=PASSWORD)
    created = invite(db, owner_access, role=Role.ADMIN)

    result = invitations.accept(db, created.token, password=PASSWORD, now=NOW)

    assert result.user.id == ana.id
    assert membership(db, company, ana.id).role is Role.ADMIN
    assert stored(db) == []
    assert auth.resolve(db, result.token, now=NOW).id == ana.id


def test_a_wrong_password_does_not_join_and_counts_as_a_failed_login(db, owner_access, company):
    ana = auth.create_user(db, email="ana@example.com", display_name="Ana", password=PASSWORD)
    created = invite(db, owner_access)

    with pytest.raises(auth.LoginFailed):
        invitations.accept(db, created.token, password="no es esta", now=NOW)

    assert membership(db, company, ana.id) is None
    assert len(stored(db)) == 1
    db.refresh(ana)
    assert ana.failed_logins == 1


def test_without_an_account_accepting_fails_like_a_login(db, owner_access):
    created = invite(db, owner_access)

    with pytest.raises(auth.LoginFailed):
        invitations.accept(db, created.token, password=PASSWORD, now=NOW)
    assert len(stored(db)) == 1


def test_someone_who_is_already_a_member_keeps_their_role(db, owner_access, company):
    created = invite(db, owner_access, role=Role.READER)
    # Mientras tanto, alguien le dio acceso con el script.
    ana = auth.create_user(db, email="ana@example.com", display_name="Ana", password=PASSWORD)
    db.add(CompanyMembership(company_id=company.id, user_id=ana.id, role=Role.ADMIN))
    db.flush()

    invitations.accept(db, created.token, password=PASSWORD, now=NOW)

    assert membership(db, company, ana.id).role is Role.ADMIN
    assert stored(db) == []


def test_an_expired_link_cannot_be_accepted(db, owner_access, company):
    ana = auth.create_user(db, email="ana@example.com", display_name="Ana", password=PASSWORD)
    created = invite(db, owner_access)

    with pytest.raises(invitations.InvitationNotFound):
        invitations.accept(db, created.token, password=PASSWORD, now=NOW + timedelta(days=8))
    assert membership(db, company, ana.id) is None


# --- Dos personas con el mismo enlace a la vez ---------------------------------------
# El enlace es de un solo uso: quien lo acepta bloquea antes la invitación, y la
# otra petición espera y después ya no la encuentra.

@pytest.fixture
def pending_invitation(engine):
    token = "enlace-de-concurrencia"
    with Session(engine) as session:
        company = Company(name="Concurrencia de invitaciones")
        session.add(company)
        session.flush()
        session.add(Invitation(company_id=company.id, email="concurrencia@example.com",
                               role=Role.READER, token_hash=hashlib.sha256(token.encode()).hexdigest(),
                               expires_at=datetime.now(timezone.utc) + timedelta(days=1)))
        session.commit()
        company_id = company.id
    yield token
    with Session(engine) as session:
        session.delete(session.get(Company, company_id))
        session.execute(text("DELETE FROM users WHERE email = 'concurrencia@example.com'"))
        session.commit()


def test_accepting_waits_for_the_invitation_lock(engine, pending_invitation):
    with Session(engine) as first, Session(engine) as second:
        first.scalars(select(Invitation).where(Invitation.email == "concurrencia@example.com")
                      .with_for_update()).one()

        second.execute(text("SET lock_timeout = '200ms'"))
        with pytest.raises(OperationalError, match="lock timeout") as error:
            invitations.register(second, pending_invitation, display_name="Ana", password="x-de-doce-letras")
        # Espera al leer la invitación, antes de crear nada; no al borrarla al final.
        assert "FOR UPDATE" in str(error.value)
