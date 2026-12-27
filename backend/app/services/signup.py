"""Crear una cuenta desde la web, si la instalación lo permite (D94).

- La cuenta no existe hasta que se abre el enlace que llega por correo: mientras, los datos
  están en `signups`. Así nada más tiene que saber si una cuenta está confirmada.
- El enlace vale una vez y caduca a los 3 días. Entonces el trabajador borra los datos.
- Al confirmar se pide la contraseña que se eligió. Cualquiera puede poner el correo de otra
  persona y una contraseña suya: si bastara con el enlace, esa persona tendría una cuenta de la
  que otro sabe la contraseña.
- Entre dos peticiones para el mismo correo pasan al menos 2 minutos, como en D60.
- Solo se guardan el SHA-256 del enlace y el hash de la contraseña.

Quien llama a `request` responde siempre lo mismo, exista o no la cuenta.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.i18n import N_, _
from app.models import Signup, User
from app.services import auth, trial
from app.services.errors import Conflict, NotFound
from app.services.password_reset import ASK_AGAIN_AFTER

LINK_TTL = timedelta(days=3)

ACCOUNT_EXISTS = N_("ya hay una cuenta con este email: entra con tu contraseña")


class SignupLinkInvalid(NotFound):
    """El enlace no existe, ya se usó o ha caducado: siempre el mismo mensaje."""

    def __init__(self) -> None:
        super().__init__(_("este enlace no existe, ya se ha usado o ha caducado"))


class WrongSignupPassword(auth.LoginFailed):
    def __init__(self) -> None:
        Exception.__init__(self, _("Esta no es la contraseña que se eligió al crear la cuenta."))


@dataclass(frozen=True, slots=True)
class Requested:
    """Lo que hay que enviar por correo. Sin `token`, el email ya tiene cuenta: se le dice."""
    token: str | None


def request(session: Session, *, email: str, display_name: str, password: str,
            now: datetime | None = None) -> Requested | None:
    """Apunta la cuenta pendiente de confirmar. None si se acaba de pedir otra."""
    now = now or _now()
    email = auth.normalize_email(email)
    exists = session.scalar(select(User.id).where(User.email == email)) is not None
    token = secrets.token_urlsafe(32)
    # Si ya hay cuenta también se apunta, vacía y con un enlace que no se envía a nadie: solo
    # sirve para no mandarle más de un correo cada 2 minutos.
    values = {"display_name": "" if exists else display_name.strip(),
              "password_hash": "" if exists else auth.hash_password(password),
              "token_hash": auth.digest(token), "created_at": now, "expires_at": now + LINK_TTL}
    created = session.scalar(
        insert(Signup).values(email=email, **values)
        .on_conflict_do_update(index_elements=[Signup.email], set_=values,
                               where=Signup.created_at <= now - ASK_AGAIN_AFTER)
        .returning(Signup.email))
    session.commit()
    if created is None:
        return None
    return Requested(token=None if exists else token)


def confirm(session: Session, token: str, *, password: str,
            now: datetime | None = None) -> auth.LoginResult:
    """Crea la cuenta, empieza su prueba y abre su sesión."""
    now = now or _now()
    pending = session.scalar(select(Signup).where(Signup.token_hash == auth.digest(token))
                             .with_for_update())
    if pending is None or now >= pending.expires_at:
        raise SignupLinkInvalid()
    if not auth.verify(pending.password_hash, password):
        raise WrongSignupPassword()
    # Mientras tanto la pudo crear una invitación o el script: no se toca.
    if session.scalar(select(User.id).where(User.email == pending.email)) is not None:
        raise Conflict(_(ACCOUNT_EXISTS))
    user = User(email=pending.email, display_name=pending.display_name or pending.email,
                password_hash=pending.password_hash, trial_ends_at=now + trial.LENGTH)
    session.add(user)
    session.delete(pending)
    try:
        session.flush()
    except IntegrityError:          # Otra petición creó la cuenta a la vez.
        session.rollback()
        raise Conflict(_(ACCOUNT_EXISTS)) from None
    return auth.LoginResult(user=user, token=auth.open_session(session, user, now=now))


def purge_expired(session: Session, now: datetime | None = None) -> int:
    """Borra las cuentas que nadie confirmó; devuelve cuántas."""
    result = session.execute(delete(Signup).where(Signup.expires_at <= (now or _now())))
    session.commit()
    return result.rowcount


def _now() -> datetime:
    return datetime.now(timezone.utc)
