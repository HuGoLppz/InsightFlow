"""Restablecer la contraseña con un enlace por correo (D60)."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.models import PasswordReset
from app.services import auth, password_reset

pytestmark = pytest.mark.db

T0 = datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)
OLD, NEW = "secreta-de-ana", "nueva-de-ana-1"


@pytest.fixture
def ana(db):
    return auth.create_user(db, email="ana@tienda.example", display_name="Ana", password=OLD)


def count(db) -> int:
    return db.scalar(select(func.count()).select_from(PasswordReset))


def test_the_link_sets_a_new_password_once_and_closes_the_sessions(db, ana):
    open_session = auth.login(db, email=ana.email, password=OLD, now=T0).token
    token = password_reset.request(db, " ANA@tienda.example ", now=T0)

    password_reset.reset(db, token, password=NEW, now=T0 + timedelta(minutes=59))

    assert auth.resolve(db, open_session, now=T0) is None
    assert auth.login(db, email=ana.email, password=NEW, now=T0).user == ana
    with pytest.raises(password_reset.ResetLinkInvalid):
        password_reset.reset(db, token, password="otra-de-ana-12", now=T0)


def test_only_the_hash_of_the_link_is_stored(db, ana):
    token = password_reset.request(db, ana.email, now=T0)

    assert db.scalar(select(PasswordReset.token_hash)) == auth.digest(token)


def test_an_unknown_email_gives_no_link(db, ana):
    assert password_reset.request(db, "nadie@x.example", now=T0) is None
    assert count(db) == 0


def test_the_link_expires_after_an_hour(db, ana):
    token = password_reset.request(db, ana.email, now=T0)

    with pytest.raises(password_reset.ResetLinkInvalid):
        password_reset.reset(db, token, password=NEW, now=T0 + timedelta(hours=1))


def test_asking_again_waits_and_then_replaces_the_link(db, ana):
    first = password_reset.request(db, ana.email, now=T0)

    # Pulsar muchas veces no llena el buzón de nadie.
    assert password_reset.request(db, ana.email, now=T0 + timedelta(seconds=119)) is None
    second = password_reset.request(db, ana.email, now=T0 + timedelta(minutes=2))

    with pytest.raises(password_reset.ResetLinkInvalid):
        password_reset.reset(db, first, password=NEW, now=T0 + timedelta(minutes=3))
    password_reset.reset(db, second, password=NEW, now=T0 + timedelta(minutes=3))


def test_a_short_password_keeps_the_link_usable(db, ana):
    token = password_reset.request(db, ana.email, now=T0)

    with pytest.raises(ValueError, match="12 caracteres"):
        password_reset.reset(db, token, password="corta", now=T0)

    password_reset.reset(db, token, password=NEW, now=T0)


def test_it_ends_the_wait_after_failed_logins(db, ana):
    for _ in range(auth.MAX_FAILURES):
        with pytest.raises(auth.LoginFailed):
            auth.login(db, email=ana.email, password="mal", now=T0)
    token = password_reset.request(db, ana.email, now=T0)

    password_reset.reset(db, token, password=NEW, now=T0)

    assert auth.login(db, email=ana.email, password=NEW, now=T0).user == ana


def test_changing_the_password_cancels_a_pending_link(db, ana):
    session_token = auth.login(db, email=ana.email, password=OLD, now=T0).token
    token = password_reset.request(db, ana.email, now=T0)

    auth.change_password(db, ana, current=OLD, new=NEW, keep=session_token)

    with pytest.raises(password_reset.ResetLinkInvalid):
        password_reset.reset(db, token, password="otra-de-ana-12", now=T0)


def test_expired_links_are_purged(db, ana):
    password_reset.request(db, ana.email, now=T0)

    assert password_reset.purge_expired(db, now=T0 + timedelta(minutes=30)) == 0
    assert password_reset.purge_expired(db, now=T0 + timedelta(hours=1)) == 1
    assert count(db) == 0
