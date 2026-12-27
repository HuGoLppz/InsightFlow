"""Verificación en dos pasos, opcional para cada usuario (D95, T54).

- Activarla: con la contraseña se da un secreto (y su QR) para la aplicación del móvil, y no
  cuenta hasta que un primer código demuestra que funciona. Entonces se enseñan, una sola vez,
  10 códigos de recuperación y se cierran las demás sesiones, que se abrieron sin ella.
- Entrar: `auth.login` ya no abre la sesión. Da el resguardo del primer paso, que caduca a los
  5 minutos, y `finish_login` abre la sesión con el código. Aceptar una invitación, igual.
- Un código usado no vale otra vez, ni ninguno anterior a él.
- Tras 5 códigos equivocados hay que esperar 15 minutos, como con la contraseña (D33), pero con
  su propio recuento: ni acertar la contraseña ni cambiarla por correo da más intentos.
- El secreto se guarda cifrado con TWO_FACTOR_KEY (.env): quien lea la base de datos no puede
  sacar códigos. De los de recuperación solo se guarda el SHA-256; con 80 bits al azar basta.
- Sin la clave, o con otra, la cuenta sigue cerrada: se entra con un código de recuperación o
  la desactiva scripts/users.py.

Las funciones hacen commit: cada una es una operación completa.
"""

from __future__ import annotations

import base64
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import segno
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.i18n import N_, _
from app.models import LoginChallenge, RecoveryCode, TwoFactor, User, UserSession
from app.services import auth, invitations, totp
from app.services.errors import Conflict, NotFound

SETUP_TTL = timedelta(minutes=30)       # Para terminar de activarla.
RECOVERY_CODES = 10
_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"      # Base32: sin 0 ni 1, que se confunden.
_RECOVERY_LENGTH = 16                               # 80 bits.

ALREADY_ON = N_("la verificación en dos pasos ya está activada")


class WrongCode(auth.LoginFailed):
    """El código no vale: equivocado, caducado o ya usado."""

    def __init__(self) -> None:
        Exception.__init__(self, _("El código no es correcto. Escribe el que ves ahora en tu "
                                   "aplicación: cada uno sirve una sola vez."))


class TooManyCodes(WrongCode):
    """En espera: ni se mira el código. Quien llega aquí ya ha acertado la contraseña."""

    def __init__(self) -> None:
        Exception.__init__(self, _("Demasiados códigos equivocados: espera {minutes} minutos y "
                                   "vuelve a probar.", minutes=auth.LOCKOUT // timedelta(minutes=1)))


class ChallengeExpired(NotFound):
    """El primer paso caducó, ya se usó, o la contraseña ha cambiado desde entonces."""

    def __init__(self) -> None:
        super().__init__(_("ha pasado demasiado tiempo: vuelve a escribir tu contraseña"))


class CannotCheckCodes(Exception):
    """Falta TWO_FACTOR_KEY, o no es la clave con la que se cifró el secreto."""

    def __init__(self) -> None:
        super().__init__(_("Ahora mismo no se pueden comprobar los códigos de tu aplicación. Entra con "
                           "un código de recuperación o pide ayuda al administrador de InsightFlow."))


@dataclass(frozen=True, slots=True)
class Setup:
    secret: bytes
    qr: str         # Una imagen SVG, como dirección «data:».


@dataclass(frozen=True, slots=True)
class Status:
    enabled: bool
    recovery_codes_left: int


def cipher_from_settings(settings: Settings) -> Fernet | None:
    """Con qué se cifran los secretos, o None si la instalación no ofrece la verificación."""
    key = settings.two_factor_key
    return Fernet(key.get_secret_value()) if key else None


def status(session: Session, user: User) -> Status:
    enabled = session.scalar(select(TwoFactor.enabled_at).where(TwoFactor.user_id == user.id)) is not None
    left = session.scalar(select(func.count()).select_from(RecoveryCode)
                          .where(RecoveryCode.user_id == user.id)) if enabled else 0
    return Status(enabled=enabled, recovery_codes_left=left)


# --- Activarla y quitarla ---------------------------------------------------------------

def begin(session: Session, user: User, *, password: str, cipher: Fernet,
          now: datetime | None = None) -> Setup:
    """Da un secreto nuevo, pidiendo la contraseña. Aún no cambia nada al entrar."""
    now = now or _now()
    auth.check_password(session, user, password, now=now)
    secret = totp.new_secret()
    values = {"secret": cipher.encrypt(secret).decode(), "created_at": now, "last_step": None,
              "failed_codes": 0, "locked_until": None}
    started = session.scalar(
        insert(TwoFactor).values(user_id=user.id, **values)
        .on_conflict_do_update(index_elements=[TwoFactor.user_id], set_=values,
                               where=TwoFactor.enabled_at.is_(None))
        .returning(TwoFactor.user_id))
    session.commit()
    if started is None:
        raise Conflict(_(ALREADY_ON))
    qr = segno.make(totp.uri(secret, account=user.email), error="m")
    return Setup(secret=secret, qr=qr.svg_data_uri(scale=4, dark="#000", light="#fff"))


def enable(session: Session, user: User, *, code: str, cipher: Fernet, keep: str,
           now: datetime | None = None) -> list[str]:
    """La activa con un primer código y devuelve los de recuperación, que no se guardan.

    Cierra las demás sesiones del usuario salvo `keep`."""
    now = now or _now()
    stored = session.execute(select(TwoFactor.secret, TwoFactor.enabled_at, TwoFactor.created_at)
                             .where(TwoFactor.user_id == user.id)).one_or_none()
    if stored is not None and stored.enabled_at is not None:
        raise Conflict(_(ALREADY_ON))
    if stored is None or now - stored.created_at >= SETUP_TTL:
        raise Conflict(_("ha pasado demasiado tiempo: vuelve a empezar la activación"))
    _claim_attempt(session, user.id, now)
    step = totp.matching_step(_decrypt(cipher, stored.secret), code.strip(), now)
    if step is None:
        raise WrongCode()
    # Con el mismo secreto que se ha comprobado: otra pestaña puede haber empezado otra vez.
    enabled = session.execute(
        update(TwoFactor)
        .where(TwoFactor.user_id == user.id, TwoFactor.enabled_at.is_(None),
               TwoFactor.secret == stored.secret)
        .values(enabled_at=now, last_step=step, failed_codes=0, locked_until=None)
        .execution_options(synchronize_session=False)).rowcount
    if not enabled:
        session.rollback()
        raise Conflict(_("la activación ha cambiado en otra ventana: vuelve a empezar"))
    codes = [_new_recovery_code() for _ in range(RECOVERY_CODES)]
    session.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    session.add_all(RecoveryCode(user_id=user.id, code_hash=auth.digest(_normalized(c))) for c in codes)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id,
                                              UserSession.token_hash != auth.digest(keep)))
    session.commit()
    return codes


def disable(session: Session, user: User, *, password: str) -> None:
    """La quita pidiendo la contraseña."""
    auth.check_password(session, user, password)
    remove(session, user)


def remove(session: Session, user: User) -> bool:
    """La quita sin pedir nada (el script). False si no la tenía."""
    # Los primeros pasos a medias, también: nadie entra porque se haya quitado entre tanto.
    session.execute(delete(LoginChallenge).where(LoginChallenge.user_id == user.id))
    session.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    removed = session.scalar(delete(TwoFactor).where(TwoFactor.user_id == user.id)
                             .returning(TwoFactor.enabled_at))
    session.commit()
    return removed is not None


# --- El segundo paso al entrar ------------------------------------------------------------

def finish_login(session: Session, challenge: str, *, code: str, cipher: Fernet | None,
                 now: datetime | None = None) -> auth.LoginResult:
    """Abre la sesión de quien ya acertó la contraseña, con un código del móvil o de recuperación.

    Si el primer paso fue aceptar una invitación, la acepta."""
    now = now or _now()
    this = LoginChallenge.token_hash == auth.digest(challenge)
    pending = session.execute(select(LoginChallenge.user_id, LoginChallenge.invitation_id)
                              .where(this, LoginChallenge.expires_at > now)).one_or_none()
    if pending is None:
        raise ChallengeExpired()
    _check(session, pending.user_id, code.strip(), cipher, now)
    # Se gasta al final: cambiar la contraseña mientras tanto lo ha borrado.
    if not session.execute(delete(LoginChallenge).where(this)).rowcount:
        session.rollback()
        raise ChallengeExpired()
    user = session.get(User, pending.user_id)
    if pending.invitation_id is not None:
        invitations.join_accepted(session, pending.invitation_id, user, now=now)
    return auth.LoginResult(user=user, token=auth.open_session(session, user, now=now))


def _check(session: Session, user_id, code: str, cipher: Fernet | None, now: datetime) -> None:
    """Gasta el código o falla. Hace commit."""
    stored = session.execute(select(TwoFactor.secret, TwoFactor.last_step)
                             .where(TwoFactor.user_id == user_id, TwoFactor.enabled_at.is_not(None))
                             ).one_or_none()
    if stored is None:
        raise ChallengeExpired()
    from_the_app = totp.looks_like_a_code(code)
    # Antes de contar el intento: si no se puede comprobar, no es un fallo de quien entra.
    secret = _decrypt(cipher, stored.secret) if from_the_app else b""
    _claim_attempt(session, user_id, now)
    used = (_use_app_code(session, user_id, secret, code, now) if from_the_app
            else _use_recovery_code(session, user_id, code))
    if not used:
        raise WrongCode()
    session.execute(update(TwoFactor).where(TwoFactor.user_id == user_id)
                    .values(failed_codes=0, locked_until=None)
                    .execution_options(synchronize_session=False))
    session.commit()


def _use_app_code(session: Session, user_id, secret: bytes, code: str, now: datetime) -> bool:
    step = totp.matching_step(secret, code, now)
    if step is None:
        return False
    # Un solo UPDATE: el mismo código enviado dos veces a la vez solo vale para una.
    return bool(session.execute(
        update(TwoFactor)
        .where(TwoFactor.user_id == user_id,
               or_(TwoFactor.last_step.is_(None), TwoFactor.last_step < step))
        .values(last_step=step).execution_options(synchronize_session=False)).rowcount)


def _use_recovery_code(session: Session, user_id, code: str) -> bool:
    return bool(session.execute(delete(RecoveryCode).where(
        RecoveryCode.user_id == user_id,
        RecoveryCode.code_hash == auth.digest(_normalized(code)))).rowcount)


def _claim_attempt(session: Session, user_id, now: datetime) -> None:
    if not auth.claim_attempt(session, TwoFactor.failed_codes, TwoFactor.locked_until,
                              TwoFactor.user_id == user_id, now):
        raise TooManyCodes()


def purge_expired(session: Session, now: datetime | None = None) -> None:
    """Borra los primeros pasos caducados y las activaciones que se quedaron a medias."""
    now = now or _now()
    session.execute(delete(LoginChallenge).where(LoginChallenge.expires_at <= now))
    session.execute(delete(TwoFactor).where(TwoFactor.enabled_at.is_(None),
                                            TwoFactor.created_at <= now - SETUP_TTL))
    session.commit()


# --- Detalles -------------------------------------------------------------------------------

def _decrypt(cipher: Fernet | None, secret: str) -> bytes:
    if cipher is None:
        raise CannotCheckCodes()
    try:
        return cipher.decrypt(secret.encode())
    except InvalidToken:
        raise CannotCheckCodes() from None


def _new_recovery_code() -> str:
    """Como ABCD-EFGH-IJKL-MNOP: se copia a mano desde un papel."""
    code = "".join(secrets.choice(_ALPHABET) for _ in range(_RECOVERY_LENGTH))
    return "-".join(code[i:i + 4] for i in range(0, _RECOVERY_LENGTH, 4))


def _normalized(code: str) -> str:
    return "".join(code.replace("-", "").split()).upper()


def from_readable(secret: str) -> bytes:
    return base64.b32decode(secret)


def _now() -> datetime:
    return datetime.now(timezone.utc)
