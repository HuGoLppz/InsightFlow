"""Script de usuarios: crear cuentas, restablecer contraseñas y dar acceso (D33)."""

from datetime import datetime, timezone

import pytest
from cryptography.fernet import Fernet

from app.models import Role
from app.services import auth, totp, two_factor
from app.services.access import require_access
from app.services.user_admin import UserAdminError, run

pytestmark = pytest.mark.db


def answers(*values):
    """Respuestas a las preguntas de contraseña, en orden."""
    queue = list(values)
    return lambda prompt: queue.pop(0)


def test_create_asks_the_password_twice_and_the_account_can_log_in(db):
    message = run(["crear", "ana@tienda.example", "--nombre", "Ana"], db, answers("clave-larga-1", "clave-larga-1"))

    assert "ana@tienda.example" in message
    assert auth.login(db, email="ana@tienda.example", password="clave-larga-1").user.display_name == "Ana"


def test_create_can_give_access_to_a_company(db, make_company):
    company = make_company("Tienda Centro")

    run(["crear", "ana@tienda.example", "--empresa", str(company.id), "--rol", "analyst"], db,
        answers("clave-larga-1", "clave-larga-1"))

    user = auth.login(db, email="ana@tienda.example", password="clave-larga-1").user
    assert require_access(db, user_id=user.id, company_id=company.id).role == Role.ANALYST


def test_passwords_that_do_not_match_create_nothing(db):
    with pytest.raises(UserAdminError, match="no coinciden"):
        run(["crear", "ana@tienda.example"], db, answers("clave-larga-1", "otra-larga-1"))

    with pytest.raises(auth.LoginFailed):
        auth.login(db, email="ana@tienda.example", password="clave-larga-1")


def test_password_resets_it_and_closes_the_sessions(db):
    run(["crear", "ana@tienda.example"], db, answers("clave-larga-1", "clave-larga-1"))
    token = auth.login(db, email="ana@tienda.example", password="clave-larga-1").token

    run(["clave", "ANA@tienda.example"], db, answers("nueva-larga-1", "nueva-larga-1"))

    assert auth.resolve(db, token) is None
    assert auth.login(db, email="ana@tienda.example", password="nueva-larga-1").user.email == "ana@tienda.example"


def test_access_gives_or_changes_the_role_in_a_company(db, make_company):
    company = make_company("Tienda Centro")
    run(["crear", "ana@tienda.example"], db, answers("clave-larga-1", "clave-larga-1"))
    user = auth.login(db, email="ana@tienda.example", password="clave-larga-1").user

    run(["acceso", "ana@tienda.example", "--empresa", str(company.id), "--rol", "reader"], db, answers())
    run(["acceso", "ana@tienda.example", "--empresa", str(company.id), "--rol", "admin"], db, answers())

    assert require_access(db, user_id=user.id, company_id=company.id).role == Role.ADMIN


def test_it_turns_off_the_second_step_of_whoever_lost_the_phone(db):
    run(["crear", "ana@tienda.example"], db, answers("clave-larga-1", "clave-larga-1"))
    user = auth.login(db, email="ana@tienda.example", password="clave-larga-1").user
    cipher, now = Fernet(Fernet.generate_key()), datetime.now(timezone.utc)
    secret = two_factor.begin(db, user, password="clave-larga-1", cipher=cipher, now=now).secret
    two_factor.enable(db, user, code=totp.code(secret, totp.step_at(now)), cipher=cipher, keep="", now=now)
    assert auth.login(db, email=user.email, password="clave-larga-1").token is None

    assert "desactivada" in run(["quitar-dos-pasos", "ANA@tienda.example"], db, answers())

    assert auth.login(db, email=user.email, password="clave-larga-1").token
    with pytest.raises(UserAdminError, match="no tiene activada"):
        run(["quitar-dos-pasos", user.email], db, answers())


@pytest.mark.parametrize("argv, error", [
    (["clave", "nadie@x.example"], "No existe ningún usuario"),
    (["quitar-dos-pasos", "nadie@x.example"], "No existe ningún usuario"),
    (["acceso", "nadie@x.example", "--empresa", "01a280d6-a74c-7564-a445-086b369fa273", "--rol", "reader"],
     "No existe ningún usuario"),
    (["crear", "ana@tienda.example", "--empresa", "01a280d6-a74c-7564-a445-086b369fa273", "--rol", "reader"],
     "No existe ninguna empresa"),
    (["crear", "ana@tienda.example", "--empresa", "no-es-un-id", "--rol", "reader"], "No existe ninguna empresa"),
    (["crear", "ana@tienda.example", "--empresa", "01a280d6-a74c-7564-a445-086b369fa273"], "van juntos"),
    (["crear", "ana@tienda.example", "--rol", "admin"], "--empresa"),
], ids=["clave-sin-usuario", "dos-pasos-sin-usuario", "acceso-sin-usuario", "empresa-inexistente", "id-no-valido",
         "empresa-sin-rol", "rol-sin-empresa"])
def test_mistakes_are_explained_and_change_nothing(db, argv, error):
    with pytest.raises(UserAdminError, match=error):
        run(argv, db, answers("clave-larga-1", "clave-larga-1"))

    with pytest.raises(auth.LoginFailed):
        auth.login(db, email="ana@tienda.example", password="clave-larga-1")


def test_an_empty_password_is_rejected(db):
    with pytest.raises(UserAdminError, match="vacía"):
        run(["crear", "ana@tienda.example"], db, answers("", ""))


def test_an_existing_email_is_rejected(db):
    run(["crear", "ana@tienda.example"], db, answers("clave-larga-1", "clave-larga-1"))

    with pytest.raises(UserAdminError, match="ya existe"):
        run(["crear", "ana@tienda.example"], db, answers("otra-larga-1", "otra-larga-1"))


def test_resetting_needs_both_passwords_to_match(db):
    run(["crear", "ana@tienda.example"], db, answers("clave-larga-1", "clave-larga-1"))

    with pytest.raises(UserAdminError, match="no coinciden"):
        run(["clave", "ana@tienda.example"], db, answers("nueva", "otra"))

    assert auth.login(db, email="ana@tienda.example", password="clave-larga-1").user.email == "ana@tienda.example"


def test_a_short_password_is_rejected(db):
    run(["crear", "ana@tienda.example"], db, answers("clave-larga-1", "clave-larga-1"))

    with pytest.raises(UserAdminError, match="12 caracteres"):
        run(["clave", "ana@tienda.example"], db, answers("once-letras", "once-letras"))
