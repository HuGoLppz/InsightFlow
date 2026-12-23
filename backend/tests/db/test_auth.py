"""Login, sesiones y contraseñas (Etapa 6, D33 y T33)."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from argon2 import PasswordHasher
from sqlalchemy import event, func, select, text, update
from sqlalchemy.orm import Session

from app.models import Role, User, UserSession
from app.services import auth

pytestmark = pytest.mark.db

T0 = datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def ana(db):
    return auth.create_user(db, email="Ana@Tienda.example ", display_name="Ana", password="secreta-de-ana")


def sessions_of(db, user) -> int:
    return db.scalar(select(func.count()).select_from(UserSession)
                     .where(UserSession.user_id == user.id))


# --- Cuentas y contraseñas -----------------------------------------------------

def test_a_new_account_stores_the_password_hashed_with_argon2(db, ana):
    assert ana.email == "ana@tienda.example"
    assert ana.password_hash.startswith("$argon2id$")
    assert "secreta-de-ana" not in ana.password_hash


def test_an_empty_password_is_rejected(db):
    with pytest.raises(ValueError, match="vacía"):
        auth.create_user(db, email="b@x.example", display_name="B", password="")


def test_a_repeated_email_is_rejected(db, ana):
    with pytest.raises(ValueError, match="ya existe"):
        auth.create_user(db, email="ana@tienda.example", display_name="Otra", password="x-de-doce-letras")


def test_the_script_can_reset_a_password_and_closes_every_session(db, ana):
    auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0)

    auth.set_password(db, ana, "nueva-de-ana-1")

    assert sessions_of(db, ana) == 0
    with pytest.raises(auth.LoginFailed):
        auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0)
    assert auth.login(db, email="ana@tienda.example", password="nueva-de-ana-1", now=T0).user == ana


def test_a_member_can_be_given_access_to_a_company(db, ana, make_company):
    company = make_company("Tienda Centro")

    auth.grant(db, ana, company, Role.ANALYST)
    auth.grant(db, ana, company, Role.ADMIN)            # Volver a dar acceso cambia el rol.

    from app.services.access import require_access
    assert require_access(db, user_id=ana.id, company_id=company.id).role == Role.ADMIN


# --- Login -----------------------------------------------------------------------

def test_login_ignores_case_and_spaces_in_the_email_and_opens_a_session(db, ana):
    result = auth.login(db, email="  ANA@tienda.example", password="secreta-de-ana", now=T0)

    assert result.user == ana
    assert len(result.token) >= 40
    assert auth.resolve(db, result.token, now=T0) == ana


def test_only_a_hash_of_the_token_is_stored(db, ana):
    token = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token

    stored = db.scalar(select(UserSession.token_hash))
    assert token not in stored and len(stored) == 64


@pytest.mark.parametrize("email, password", [
    ("ana@tienda.example", "otra"), ("nadie@tienda.example", "secreta-de-ana"), ("ana@tienda.example", ""),
], ids=["contraseña", "email", "vacía"])
def test_a_failed_login_gives_the_same_error_whatever_failed(db, ana, email, password):
    with pytest.raises(auth.LoginFailed) as error:
        auth.login(db, email=email, password=password, now=T0)

    assert str(error.value) == "El email o la contraseña no son correctos."
    assert sessions_of(db, ana) == 0


def test_a_user_without_password_cannot_log_in(db, make_user):
    make_user("sin@clave.example")

    with pytest.raises(auth.LoginFailed):
        auth.login(db, email="sin@clave.example", password="", now=T0)


def test_five_failures_in_a_row_make_the_account_wait_15_minutes(db, ana):
    for _ in range(5):
        with pytest.raises(auth.LoginFailed):
            auth.login(db, email="ana@tienda.example", password="mal", now=T0)

    # Ni siquiera la buena sirve mientras espera, y el mensaje no lo delata.
    with pytest.raises(auth.LoginFailed, match="no son correctos"):
        auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0 + timedelta(minutes=14))
    assert auth.login(db, email="ana@tienda.example", password="secreta-de-ana",
                      now=T0 + timedelta(minutes=15)).user == ana


def test_four_failures_do_not_lock_and_a_success_resets_the_count(db, ana):
    for _ in range(4):
        with pytest.raises(auth.LoginFailed):
            auth.login(db, email="ana@tienda.example", password="mal", now=T0)
    auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0)
    for _ in range(4):
        with pytest.raises(auth.LoginFailed):
            auth.login(db, email="ana@tienda.example", password="mal", now=T0)

    assert auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).user == ana


def test_a_wrong_password_while_waiting_does_not_extend_the_wait(db, ana):
    for _ in range(5):
        with pytest.raises(auth.LoginFailed):
            auth.login(db, email="ana@tienda.example", password="mal", now=T0)
    with pytest.raises(auth.LoginFailed):
        auth.login(db, email="ana@tienda.example", password="mal", now=T0 + timedelta(minutes=10))

    assert auth.login(db, email="ana@tienda.example", password="secreta-de-ana",
                      now=T0 + timedelta(minutes=15)).user == ana


def test_simultaneous_failures_are_all_counted(engine):
    """Hacen falta conexiones y commits reales: dos peticiones a la vez leían el mismo contador."""
    email, attempts = "a-la-vez@tienda.example", 8
    with Session(engine) as session:
        user_id = auth.create_user(session, email=email, display_name="X", password="secreta-de-x").id
    ready = threading.Barrier(attempts)

    def fail(_):
        with Session(engine) as session:
            ready.wait()
            with pytest.raises(auth.LoginFailed):
                auth.login(session, email=email, password="mal", now=T0)

    try:
        with ThreadPoolExecutor(attempts) as pool:
            list(pool.map(fail, range(attempts)))
        with Session(engine) as session:
            assert session.get(User, user_id).locked_until == T0 + timedelta(minutes=15)
            with pytest.raises(auth.LoginFailed):
                auth.login(session, email=email, password="secreta-de-x", now=T0)
    finally:
        with Session(engine) as session:
            session.delete(session.get(User, user_id))
            session.commit()


def test_an_attempt_counts_before_its_password_is_checked(db, ana, monkeypatch):
    # Así, muchas peticiones a la vez no prueban más contraseñas que las permitidas.
    seen = []
    monkeypatch.setattr(auth, "_verify", lambda *_: seen.append(
        db.scalar(select(User.failed_logins).where(User.id == ana.id))) or False)

    with pytest.raises(auth.LoginFailed):
        auth.login(db, email="ana@tienda.example", password="mal", now=T0)

    assert seen == [1]


# --- Duración de la sesión -----------------------------------------------------------

def test_a_session_ends_after_8_hours_without_use(db, ana):
    token = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token

    used = T0 + timedelta(hours=7, minutes=59)
    assert auth.resolve(db, token, now=used) == ana              # Cada uso la renueva.
    assert auth.resolve(db, token, now=used + timedelta(hours=8)) == ana
    last = used + timedelta(hours=8)
    assert auth.resolve(db, token, now=last + timedelta(hours=8, seconds=1)) is None


def test_a_session_ends_after_7_days_even_if_used(db, ana):
    token = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token
    moment = T0
    while moment < T0 + timedelta(days=7) - timedelta(hours=6):
        moment += timedelta(hours=6)
        assert auth.resolve(db, token, now=moment) == ana

    assert auth.resolve(db, token, now=T0 + timedelta(days=7)) is None


def test_activity_is_written_at_most_once_a_minute(db, ana):
    token = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token
    stored = db.scalar(select(UserSession))

    auth.resolve(db, token, now=T0 + timedelta(seconds=59))
    assert stored.last_seen_at == T0
    auth.resolve(db, token, now=T0 + timedelta(seconds=61))
    assert stored.last_seen_at == T0 + timedelta(seconds=61)


@pytest.mark.parametrize("token", ["", "no-es-un-token", "x" * 43], ids=["vacío", "corto", "inventado"])
def test_an_unknown_token_has_no_user(db, ana, token):
    auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0)

    assert auth.resolve(db, token, now=T0) is None


@pytest.mark.parametrize("later", [timedelta(minutes=2), timedelta(days=8)], ids=["abierta", "caducada"])
def test_a_session_closed_by_another_request_at_the_same_time_has_no_user(db, ana, later):
    token = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token
    connection, closed = db.connection(), []

    @event.listens_for(connection, "before_cursor_execute")
    def close_first(conn, cursor, statement, *_):
        # «Salir» borra la sesión entre que la petición la lee y la actualiza.
        if statement.startswith(("UPDATE user_sessions", "DELETE FROM user_sessions")) and not closed:
            closed.append(True)
            conn.execute(text("DELETE FROM user_sessions"))

    try:
        assert auth.resolve(db, token, now=T0 + later) is None
    finally:
        event.remove(connection, "before_cursor_execute", close_first)
    assert closed


# --- Cerrar sesión y cambiar la contraseña ----------------------------------------------

def test_logout_closes_only_that_session(db, ana):
    here = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token
    there = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token

    auth.logout(db, here)

    assert auth.resolve(db, here, now=T0) is None
    assert auth.resolve(db, there, now=T0) == ana


def test_changing_the_password_needs_the_current_one(db, ana):
    token = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token

    with pytest.raises(auth.WrongPassword):
        auth.change_password(db, ana, current="mal", new="nueva-de-ana-1", keep=token)

    assert auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).user == ana


def confirm(db, user, password, now=T0):
    auth.check_password(db, user, password, now=now)


def test_confirming_with_the_password_also_waits_after_five_failures(db, ana):
    # Con una sesión ajena abierta no se pueden probar contraseñas sin límite.
    for _ in range(5):
        with pytest.raises(auth.WrongPassword, match="no es correcta"):
            confirm(db, ana, "mal")

    with pytest.raises(auth.WrongPassword, match="15 minutos"):
        confirm(db, ana, "secreta-de-ana", now=T0 + timedelta(minutes=14))
    confirm(db, ana, "secreta-de-ana", now=T0 + timedelta(minutes=15))


def test_the_login_and_the_confirmations_share_the_same_count(db, ana):
    for _ in range(2):
        with pytest.raises(auth.LoginFailed):
            auth.login(db, email="ana@tienda.example", password="mal", now=T0)
    for _ in range(3):
        with pytest.raises(auth.WrongPassword):
            confirm(db, ana, "mal")

    with pytest.raises(auth.LoginFailed):
        auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0)


def test_a_right_confirmation_resets_the_count(db, ana):
    for _ in range(4):
        with pytest.raises(auth.WrongPassword):
            confirm(db, ana, "mal")
    confirm(db, ana, "secreta-de-ana")
    db.refresh(ana)

    assert (ana.failed_logins, ana.locked_until) == (0, None)


def test_a_new_password_that_is_not_valid_does_not_count_as_a_failure(db, ana):
    for _ in range(6):
        with pytest.raises(ValueError, match="12 caracteres"):
            auth.change_password(db, ana, current="secreta-de-ana", new="corta", keep="x")

    confirm(db, ana, "secreta-de-ana")


def test_changing_the_password_keeps_this_session_and_closes_the_others(db, ana):
    here = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token
    there = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token

    auth.change_password(db, ana, current="secreta-de-ana", new="nueva-de-ana-1", keep=here)

    assert auth.resolve(db, here, now=T0) == ana
    assert auth.resolve(db, there, now=T0) is None
    assert auth.login(db, email="ana@tienda.example", password="nueva-de-ana-1", now=T0).user == ana


def test_the_new_password_cannot_be_empty(db, ana):
    token = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token

    with pytest.raises(ValueError, match="vacía"):
        auth.change_password(db, ana, current="secreta-de-ana", new="", keep=token)


def test_sessions_of_other_users_are_untouched(db, ana):
    bea = auth.create_user(db, email="bea@tienda.example", display_name="Bea", password="otra-de-beatriz")
    hers = auth.login(db, email="bea@tienda.example", password="otra-de-beatriz", now=T0).token
    mine = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token

    auth.change_password(db, ana, current="secreta-de-ana", new="nueva-de-ana-1", keep=mine)
    auth.set_password(db, ana, "otra-mas-de-ana")

    assert auth.resolve(db, hers, now=T0) == bea


def test_deleting_a_user_deletes_their_sessions(db, ana):
    auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0)

    db.delete(ana)
    db.flush()

    assert db.scalar(select(func.count()).select_from(UserSession)) == 0
    assert db.scalar(select(func.count()).select_from(User)) == 0


def test_after_waiting_the_count_starts_again(db, ana):
    for _ in range(5):
        with pytest.raises(auth.LoginFailed):
            auth.login(db, email="ana@tienda.example", password="mal", now=T0)
    after = T0 + timedelta(minutes=15)
    with pytest.raises(auth.LoginFailed):
        auth.login(db, email="ana@tienda.example", password="mal", now=after)

    assert auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=after).user == ana


def test_resetting_the_password_lifts_the_wait(db, ana):
    for _ in range(5):
        with pytest.raises(auth.LoginFailed):
            auth.login(db, email="ana@tienda.example", password="mal", now=T0)

    auth.set_password(db, ana, "nueva-de-ana-1")

    assert auth.login(db, email="ana@tienda.example", password="nueva-de-ana-1", now=T0).user == ana


# --- Limpieza de sesiones caducadas (pendiente de la entrada 44) ---------------

def test_purging_removes_exactly_the_sessions_that_no_longer_open(db, ana):
    def open_session(at):
        return auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=at).token

    now = T0 + timedelta(hours=8, seconds=1)
    idle = open_session(T0)                                   # Sin uso desde T0: más de 8 horas.
    old = open_session(now - timedelta(days=7))               # Cumple 7 días justo ahora...
    db.execute(update(UserSession).where(UserSession.token_hash == auth.digest(old))
               .values(last_seen_at=now - timedelta(minutes=5)))   # ...aunque se usó hace poco.
    fresh = open_session(T0 + timedelta(hours=7))

    assert auth.purge_expired_sessions(db, now=now) == 2

    assert sessions_of(db, ana) == 1
    assert auth.resolve(db, fresh, now=now) == ana
    assert auth.resolve(db, idle, now=now) is None


def test_purging_keeps_a_session_at_the_exact_limit_like_resolve(db, ana):
    token = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token
    limit = T0 + timedelta(hours=8)

    assert auth.purge_expired_sessions(db, now=limit) == 0
    assert auth.resolve(db, token, now=limit) == ana


# --- Longitud mínima (D58) --------------------------------------------------------------

SHORT, LONG_ENOUGH = "once-letras", "doce-letras!"


def test_every_new_password_needs_twelve_characters(db, ana):
    token = auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0).token

    with pytest.raises(ValueError, match="12 caracteres"):
        auth.create_user(db, email="b@x.example", display_name="B", password=SHORT)
    with pytest.raises(ValueError, match="12 caracteres"):
        auth.set_password(db, ana, SHORT)
    with pytest.raises(ValueError, match="12 caracteres"):
        auth.change_password(db, ana, current="secreta-de-ana", new=SHORT, keep=token)

    auth.change_password(db, ana, current="secreta-de-ana", new=LONG_ENOUGH, keep=token)
    assert auth.login(db, email="ana@tienda.example", password=LONG_ENOUGH, now=T0).user == ana


def test_a_shorter_password_from_before_still_logs_in(db, ana):
    ana.password_hash = PasswordHasher().hash("corta")
    db.flush()

    assert auth.login(db, email="ana@tienda.example", password="corta", now=T0).user == ana
