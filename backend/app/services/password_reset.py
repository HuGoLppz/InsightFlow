"""«He olvidado mi contraseña»: un enlace de un solo uso por correo (D60).

- El enlace caduca en una hora. Pedir otro sustituye al anterior.
- Entre dos peticiones para la misma cuenta pasan al menos 2 minutos: así nadie puede
  llenar el buzón de otra persona.
- Solo se guarda el SHA-256 del enlace, como de las sesiones y las invitaciones.
- Al usarlo se cierran todas las sesiones de la cuenta y acaba la espera por intentos
  fallidos. Cambiar la contraseña de cualquier otra forma anula el enlace.

Quien llama a `request` responde siempre lo mismo, exista o no la cuenta.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.i18n import _
from app.models import PasswordReset, User
from app.services import auth
from app.services.errors import NotFound

RESET_TTL = timedelta(hours=1)
ASK_AGAIN_AFTER = timedelta(minutes=2)


class ResetLinkInvalid(NotFound):
    """El enlace no existe, ya se usó o ha caducado: siempre el mismo mensaje."""

    def __init__(self) -> None:
        super().__init__(_("este enlace no existe, ya se ha usado o ha caducado"))


def request(session: Session, email: str, *, now: datetime | None = None) -> str | None:
    """El token de un enlace nuevo, o None si no hay cuenta o se acaba de pedir otro."""
    now = now or _now()
    user_id = session.scalar(select(User.id).where(User.email == auth.normalize_email(email)))
    if user_id is None:
        return None
    token = secrets.token_urlsafe(32)
    values = {"token_hash": auth.digest(token), "created_at": now, "expires_at": now + RESET_TTL}
    # Una por cuenta. La espera se comprueba en la misma orden: dos peticiones a la vez
    # tampoco envían dos correos.
    created = session.scalar(
        insert(PasswordReset).values(user_id=user_id, **values)
        .on_conflict_do_update(index_elements=[PasswordReset.user_id], set_=values,
                               where=PasswordReset.created_at <= now - ASK_AGAIN_AFTER)
        .returning(PasswordReset.user_id))
    session.commit()
    return token if created is not None else None


def reset(session: Session, token: str, *, password: str, now: datetime | None = None) -> None:
    """Pone la contraseña nueva. El enlace deja de valer y se cierran las sesiones."""
    stored = session.scalar(select(PasswordReset)
                            .where(PasswordReset.token_hash == auth.digest(token))
                            .with_for_update())
    if stored is None or (now or _now()) >= stored.expires_at:
        raise ResetLinkInvalid()
    auth.set_password(session, session.get(User, stored.user_id), password)


def purge_expired(session: Session, now: datetime | None = None) -> int:
    """Borra los enlaces caducados que nadie usó; devuelve cuántos."""
    result = session.execute(delete(PasswordReset).where(PasswordReset.expires_at <= (now or _now())))
    session.commit()
    return result.rowcount


def _now() -> datetime:
    return datetime.now(timezone.utc)
