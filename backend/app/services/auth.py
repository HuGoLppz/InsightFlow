"""Login, sesiones y contraseñas (Etapa 6, D33 y T33).

- Las contraseñas se guardan cifradas con Argon2id; nunca en claro.
- Una sesión es un token aleatorio que va en una cookie. En la base de datos solo
  se guarda su SHA-256: quien lea la tabla no puede usar las sesiones.
- Una sesión se cierra tras 8 horas sin uso y, en cualquier caso, a los 7 días.
- Tras 5 intentos fallidos seguidos, la cuenta espera 15 minutos. El error es el
  mismo falle lo que falle, para no revelar qué cuentas existen. Confirmar algo con la
  contraseña cuenta igual: una sesión ajena abierta no sirve para adivinarla (T50).
- Con la verificación en dos pasos (D95), la contraseña no abre la sesión: da un resguardo
  de 5 minutos para el segundo paso (two_factor.py).

Las funciones hacen commit: cada una es una operación completa.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import ColumnElement, case, delete, or_, select, update
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.config import Settings
from app.i18n import _
from app.models import (Company, CompanyMembership, LoginChallenge, PasswordReset, Role, TwoFactor,
                        User, UserSession)

IDLE_TIMEOUT = timedelta(hours=8)
MAX_AGE = timedelta(days=7)
MAX_FAILURES = 5
LOCKOUT = timedelta(minutes=15)
CHALLENGE_TTL = timedelta(minutes=5)    # Para escribir el código del segundo paso (D95).
MIN_PASSWORD_LENGTH = 12         # D58. Solo para contraseñas nuevas: las de antes siguen valiendo.
TOUCH_EVERY = timedelta(minutes=1)      # La última actividad se escribe como mucho así de a menudo.

_hasher = PasswordHasher()
# Con un email que no existe se verifica contra este hash, para tardar lo mismo (T33).
_DUMMY_HASH = _hasher.hash("insightflow-cuenta-inexistente")


class LoginFailed(Exception):
    """Email o contraseña incorrectos, o cuenta en espera: siempre el mismo mensaje."""

    def __init__(self) -> None:
        super().__init__(_("El email o la contraseña no son correctos."))


class WrongPassword(Exception):
    """La contraseña actual no es la correcta (al cambiarla o al borrar algo)."""

    def __init__(self) -> None:
        super().__init__(_("La contraseña actual no es correcta."))


class TooManyAttempts(WrongPassword):
    """La cuenta está en espera: ni se mira la contraseña. A quien ya ha entrado se le dice."""

    def __init__(self) -> None:
        Exception.__init__(self, _("Demasiados intentos con una contraseña que no es la tuya: "
                                   "espera {minutes} minutos y vuelve a probar.",
                                   minutes=LOCKOUT // timedelta(minutes=1)))


@dataclass(frozen=True, slots=True)
class LoginResult:
    user: User
    # El de la sesión: va en la cookie y no se guarda en ningún sitio. None si aún falta el
    # segundo paso (D95): entonces hay `challenge`, y con él sigue two_factor.finish_login.
    token: str | None
    challenge: str | None = None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def language_of(session: Session, email: str) -> str | None:
    """El idioma que ha elegido el dueño de ese email (D119); None sin cuenta o sin elegir."""
    return session.scalar(select(User.language).where(User.email == normalize_email(email)))


# --- Cuentas (las crea el script, D33) -----------------------------------------------

def create_user(session: Session, *, email: str, display_name: str, password: str) -> User:
    email = normalize_email(email)
    if session.scalar(select(User.id).where(User.email == email)) is not None:
        raise ValueError(f"ya existe un usuario con el email «{email}»")   # i18n: no (scripts/users.py)
    user = User(email=email, display_name=display_name.strip() or email,
                password_hash=hash_password(password))
    session.add(user)
    session.commit()
    return user


def set_password(session: Session, user: User, password: str) -> None:
    """Pone una contraseña nueva sin pedir la actual (script) y cierra todas sus sesiones."""
    user.password_hash = hash_password(password)
    user.failed_logins, user.locked_until = 0, None
    _cancel_pending(session, user)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.commit()


def grant(session: Session, user: User, company: Company, role: Role) -> None:
    """Da acceso a una empresa con un rol; si ya lo tenía, cambia el rol."""
    membership = session.get(CompanyMembership, (company.id, user.id))
    if membership is None:
        session.add(CompanyMembership(company_id=company.id, user_id=user.id, role=role))
    else:
        membership.role = role
    session.commit()


# --- Login y sesiones -------------------------------------------------------------------

def login(session: Session, *, email: str, password: str, now: datetime | None = None,
          lockout: bool = True, invitation_id: uuid.UUID | None = None) -> LoginResult:
    """Con la verificación en dos pasos no abre la sesión: ver LoginResult. `invitation_id`,
    la invitación que se acepta al terminar. Sin `lockout`, los fallos no se cuentan ni hacen
    esperar a la cuenta (D66)."""
    now = now or _now()
    user = session.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None or user.password_hash is None:
        verify(_DUMMY_HASH, password)
        raise LoginFailed()
    password_hash = user.password_hash
    if lockout and not _claim_attempt(session, user, now):
        verify(_DUMMY_HASH, password)          # Ni se mira la contraseña ni se alarga la espera.
        raise LoginFailed()
    if not verify(password_hash, password):
        raise LoginFailed()

    user.failed_logins, user.locked_until = 0, None
    if _hasher.check_needs_rehash(user.password_hash):
        user.password_hash = _hasher.hash(password)
    if session.scalar(select(TwoFactor.enabled_at).where(TwoFactor.user_id == user.id)) is not None:
        return LoginResult(user=user, token=None,
                           challenge=_open_challenge(session, user, invitation_id, now))
    return LoginResult(user=user, token=open_session(session, user, now=now))


def _open_challenge(session: Session, user: User, invitation_id: uuid.UUID | None,
                    now: datetime) -> str:
    """El resguardo de haber acertado la contraseña, para el segundo paso (D95)."""
    token = secrets.token_urlsafe(32)
    session.add(LoginChallenge(token_hash=digest(token), user_id=user.id, invitation_id=invitation_id,
                               expires_at=now + CHALLENGE_TTL))
    session.commit()
    return token


def is_shared_account(settings: Settings, email: str) -> bool:
    """Si es la cuenta compartida de una demo pública (D66)."""
    shared = settings.shared_account_email
    return bool(shared) and normalize_email(shared) == normalize_email(email)


def _claim_attempt(session: Session, user: User, now: datetime) -> bool:
    """Apunta un intento con la contraseña; False si la cuenta está en espera."""
    return claim_attempt(session, User.failed_logins, User.locked_until, User.id == user.id, now)


def claim_attempt(session: Session, failures: InstrumentedAttribute[int],
                  locked_until: InstrumentedAttribute[datetime | None], this: ColumnElement[bool],
                  now: datetime) -> bool:
    """Apunta un intento antes de mirar el secreto; False si toca esperar. Vale para la
    contraseña y para los códigos (D95): cada uno, con sus dos columnas y su fila, `this`.

    Se cuenta como fallido, y un login correcto lo borra. Contarlo después dejaría que
    muchas peticiones a la vez probaran más contraseñas que las permitidas. Es un solo
    UPDATE: PostgreSQL las pone en fila y ninguna cuenta se pierde. El quinto intento
    deja ya puesta la espera, así que tampoco se pierde si el proceso se cae.
    """
    last = failures + 1 >= MAX_FAILURES
    claimed = session.execute(
        update(failures.class_)
        .where(this, or_(locked_until.is_(None), locked_until <= now))
        .values({failures: case((last, 0), else_=failures + 1),
                 locked_until: case((last, now + LOCKOUT), else_=None)})
        .execution_options(synchronize_session=False)).rowcount
    session.commit()        # Suelta la fila antes de verificar, que es lento. Y recarga `user`.
    return bool(claimed)


def open_session(session: Session, user: User, *, now: datetime | None = None) -> str:
    """Abre una sesión para el usuario y devuelve su token, que va en la cookie."""
    now = now or _now()
    token = secrets.token_urlsafe(32)
    session.add(UserSession(user_id=user.id, token_hash=digest(token), last_seen_at=now,
                            expires_at=now + MAX_AGE))
    session.commit()
    return token


def resolve(session: Session, token: str, now: datetime | None = None) -> User | None:
    """El usuario de una sesión abierta, o None si no existe o ha caducado."""
    if not token:
        return None
    now = now or _now()
    this = UserSession.token_hash == digest(token)
    stored = session.execute(select(UserSession.user_id, UserSession.expires_at,
                                    UserSession.last_seen_at).where(this)).one_or_none()
    if stored is None:
        return None
    # Con UPDATE y DELETE directos: otra petición puede cerrar la sesión ahora mismo.
    if now >= stored.expires_at or now - stored.last_seen_at > IDLE_TIMEOUT:
        session.execute(delete(UserSession).where(this))
        session.commit()
        return None
    if now - stored.last_seen_at >= TOUCH_EVERY:
        still_open = session.execute(
            update(UserSession).where(this).values(last_seen_at=now)).rowcount
        session.commit()
        if not still_open:
            return None
    return session.get(User, stored.user_id)


def purge_expired_sessions(session: Session, now: datetime | None = None) -> int:
    """Borra las sesiones que `resolve` ya no abriría; devuelve cuántas.

    Una sesión caducada se borra al intentar usarla, pero la que nadie vuelve a
    usar se quedaría en la tabla: el trabajador llama a esto de vez en cuando.
    Mismas reglas que `resolve`: 7 días desde el login, o más de 8 horas sin uso.
    """
    now = now or _now()
    result = session.execute(delete(UserSession).where(
        (UserSession.expires_at <= now) | (UserSession.last_seen_at < now - IDLE_TIMEOUT)))
    session.commit()
    return result.rowcount


def logout(session: Session, token: str) -> None:
    """Cierra solo esta sesión (D33)."""
    session.execute(delete(UserSession).where(UserSession.token_hash == digest(token)))
    session.commit()


def check_password(session: Session, user: User, password: str, *,
                   now: datetime | None = None) -> None:
    """Confirma con la contraseña algo delicado que pide quien ya ha entrado.

    Los fallos cuentan y hacen esperar como los del login, y juntos con ellos. Hace commit:
    hay que llamarla antes de cambiar o bloquear nada."""
    password_hash = user.password_hash
    if not _claim_attempt(session, user, now or _now()):
        raise TooManyAttempts()
    if password_hash is None or not verify(password_hash, password):
        raise WrongPassword()
    user.failed_logins, user.locked_until = 0, None
    session.commit()


def change_password(session: Session, user: User, *, current: str, new: str, keep: str) -> None:
    """Cambia la contraseña pidiendo la actual; cierra todas las sesiones salvo `keep`."""
    check_password(session, user, current)
    user.password_hash = hash_password(new)
    _cancel_pending(session, user)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id,
                                              UserSession.token_hash != digest(keep)))
    session.commit()


def _cancel_pending(session: Session, user: User) -> None:
    """Con la contraseña cambiada dejan de valer el enlace para restablecerla (D60) y los
    logins a los que les falta el código (D95).

    Va antes de cerrar las sesiones: si uno de esos logins está terminando ahora mismo, este
    borrado lo espera, y la sesión que abra se cierra después con las demás."""
    session.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    session.execute(delete(LoginChallenge).where(LoginChallenge.user_id == user.id))


# --- Detalles -----------------------------------------------------------------------------

def check_new_password(password: str) -> None:
    """Falla (ValueError) si la contraseña no vale como contraseña nueva (D58)."""
    if not password:
        raise ValueError(_("la contraseña no puede estar vacía"))
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(_("la contraseña tiene que tener al menos {min} caracteres",
                           min=MIN_PASSWORD_LENGTH))


def hash_password(password: str) -> str:
    """Cifra una contraseña nueva. Todas pasan por aquí, así que aquí se exige el mínimo."""
    check_new_password(password)
    return _hasher.hash(password)


def verify(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def digest(token: str) -> str:
    """SHA-256 de un token: lo único que se guarda de una sesión o de una invitación."""
    return hashlib.sha256(token.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)
