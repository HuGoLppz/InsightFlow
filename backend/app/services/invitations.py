"""Invitaciones a una empresa con un enlace de un solo uso (InsightFlow.md §5, D44).

- Solo el propietario invita, ve las invitaciones y las revoca (D45).
- El enlace lleva un token aleatorio. Se devuelve una sola vez, al invitar; en la
  base de datos solo se guarda su SHA-256, como de las sesiones (T33).
- Caduca a los 7 días. Invitar otra vez al mismo email sustituye el enlace anterior.
- Al invitar no se dice si el email tiene cuenta. Quien abre el enlace elige: crear
  la cuenta (nombre y contraseña) o entrar con la suya. En los dos casos queda con
  la sesión iniciada y la invitación se borra.
- Un enlace desconocido, ya usado o caducado da siempre la misma respuesta.

Aceptar ocurre antes de entrar en ninguna empresa, como el login: estas funciones
trabajan con el rol propietario de la conexión, al que no se aplican las políticas
de seguridad a nivel de fila. Por eso filtran siempre por el token.
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import ColumnElement, delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.i18n import N_, _
from app.models import Company, CompanyMembership, Invitation, Role, User
from app.services import activity
from app.services.activity import Action
from app.services import auth
from app.services.access import CompanyAccess, Permission
from app.services.errors import Conflict, NotFound

INVITATION_TTL = timedelta(days=7)

ALREADY_MEMBER = N_("esta persona ya es miembro de la empresa")
ACCOUNT_EXISTS = N_("ya hay una cuenta con este email: para aceptar la invitación, entra con tu "
                    "contraseña")


class InvitationNotFound(NotFound):
    """El enlace no existe, ya se usó o ha caducado: siempre el mismo mensaje."""

    def __init__(self) -> None:
        super().__init__(_("esta invitación no existe, ya se ha usado o ha caducado"))


@dataclass(frozen=True, slots=True)
class PendingInvitation:
    id: uuid.UUID
    email: str
    role: Role
    invited_by_name: str | None
    created_at: datetime
    expires_at: datetime
    expired: bool


@dataclass(frozen=True, slots=True)
class CreatedInvitation:
    invitation: PendingInvitation
    token: str      # Para el enlace. No se guarda en ningún sitio.


@dataclass(frozen=True, slots=True)
class InvitationInfo:
    """Lo que ve quien abre el enlace."""
    company_id: uuid.UUID
    company_name: str
    email: str
    role: Role
    expires_at: datetime


# --- El propietario ------------------------------------------------------------------

def create_invitation(session: Session, *, access: CompanyAccess, email: str, role: Role,
                      now: datetime | None = None) -> CreatedInvitation:
    """Invita a un email con un rol y devuelve el enlace. Solo el propietario."""
    access.require(Permission.MANAGE_MEMBERS)
    access.require_trial(_("el periodo de prueba de esta empresa ha terminado: ya no permite invitar a "
                           "nadie"))
    now = now or _now()
    email = auth.normalize_email(email)
    is_member = session.scalar(
        select(CompanyMembership.user_id)
        .join(User, User.id == CompanyMembership.user_id)
        .where(CompanyMembership.company_id == access.company_id, User.email == email))
    if is_member is not None:
        raise Conflict(_(ALREADY_MEMBER))

    token = secrets.token_urlsafe(32)
    values = {"invited_by": access.user_id, "role": role, "token_hash": auth.digest(token),
              "created_at": now, "expires_at": now + INVITATION_TTL}
    # Una por persona y empresa: si ya la había, se sustituye en la misma orden.
    invitation_id = session.scalar(
        insert(Invitation)
        .values(company_id=access.company_id, email=email, **values)
        .on_conflict_do_update(index_elements=[Invitation.company_id, Invitation.email],
                               set_=values)
        .returning(Invitation.id))
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.MEMBER_INVITED, target=email, detail=role.value)
    session.commit()
    [invitation] = _pending(session, access.company_id, now, Invitation.id == invitation_id)
    return CreatedInvitation(invitation=invitation, token=token)


def list_invitations(session: Session, *, access: CompanyAccess,
                     now: datetime | None = None) -> list[PendingInvitation]:
    """Las invitaciones sin aceptar, caducadas o no, por email. Solo el propietario."""
    access.require(Permission.MANAGE_MEMBERS)
    return _pending(session, access.company_id, now or _now())


def revoke_invitation(session: Session, *, access: CompanyAccess,
                      invitation_id: uuid.UUID) -> None:
    """Anula una invitación: su enlace deja de valer. Solo el propietario."""
    access.require(Permission.MANAGE_MEMBERS)
    email = session.scalar(delete(Invitation).where(
        Invitation.id == invitation_id, Invitation.company_id == access.company_id)
        .returning(Invitation.email))
    if email is None:
        raise NotFound(_("esta invitación no existe"))
    activity.record(session, company_id=access.company_id, user_id=access.user_id,
                    action=Action.INVITATION_REVOKED, target=email)
    session.commit()


# --- Quien abre el enlace ------------------------------------------------------------

def describe(session: Session, token: str, *, now: datetime | None = None) -> InvitationInfo:
    """A qué empresa y con qué rol invita el enlace."""
    invitation = _valid(session, token, now or _now())
    company_name = session.scalar(select(Company.name).where(Company.id == invitation.company_id))
    return InvitationInfo(company_id=invitation.company_id, company_name=company_name,
                          email=invitation.email, role=invitation.role,
                          expires_at=invitation.expires_at)


def register(session: Session, token: str, *, display_name: str, password: str,
             now: datetime | None = None) -> auth.LoginResult:
    """Crea la cuenta del email invitado, la une a la empresa y abre su sesión.

    Si la empresa está en prueba, la cuenta acaba el mismo día (D94). Sin fecha, bastaría con
    invitarse a uno mismo con otro correo para no caducar nunca."""
    now = now or _now()
    invitation = _valid(session, token, now, lock=True)
    if session.scalar(select(User.id).where(User.email == invitation.email)) is not None:
        raise Conflict(_(ACCOUNT_EXISTS))
    user = User(email=invitation.email, display_name=display_name.strip() or invitation.email,
                password_hash=auth.hash_password(password),
                trial_ends_at=session.scalar(select(Company.trial_ends_at)
                                             .where(Company.id == invitation.company_id)))
    session.add(user)
    try:
        session.flush()
    except IntegrityError:          # Otra petición creó la cuenta a la vez.
        session.rollback()
        raise Conflict(_(ACCOUNT_EXISTS)) from None
    _join(session, invitation, user)
    return auth.LoginResult(user=user, token=auth.open_session(session, user, now=now))


def accept(session: Session, token: str, *, password: str,
           now: datetime | None = None) -> auth.LoginResult:
    """Entra con la cuenta del email invitado, la une a la empresa y abre su sesión.

    Una contraseña incorrecta, o un email sin cuenta, falla como un login (LoginFailed):
    cuenta como intento fallido y no revela qué cuentas existen. Con la verificación en dos
    pasos no acepta nada todavía: lo hace `join_accepted` tras el código (D95).
    """
    now = now or _now()
    invitation = _valid(session, token, now)
    result = auth.login(session, email=invitation.email, password=password, now=now,
                        invitation_id=invitation.id)
    if result.token is None:
        return result
    # El login hace commit; se vuelve a buscar la invitación, ahora bloqueada.
    _join(session, _valid(session, token, now, lock=True), result.user)
    return result


def join_accepted(session: Session, invitation_id: uuid.UUID, user: User, *, now: datetime) -> None:
    """Une a la empresa a quien aceptó la invitación y acaba de dar el código (D95)."""
    _join(session, _usable(session, Invitation.id == invitation_id, now, lock=True), user)


# --- Detalles ------------------------------------------------------------------------

def _valid(session: Session, token: str, now: datetime, *, lock: bool = False) -> Invitation:
    return _usable(session, Invitation.token_hash == auth.digest(token), now, lock=lock)


def _usable(session: Session, this: ColumnElement[bool], now: datetime, *, lock: bool) -> Invitation:
    # Una empresa que se está borrando no admite a nadie más (D61).
    query = (select(Invitation).join(Company, Company.id == Invitation.company_id)
             .where(this, Company.delete_after.is_(None)))
    if lock:
        # El enlace es de un solo uso: otra petición con el mismo espera aquí.
        query = query.with_for_update(of=Invitation)
    invitation = session.scalar(query.execution_options(populate_existing=True))
    if invitation is None or now >= invitation.expires_at:
        raise InvitationNotFound()
    return invitation


def _join(session: Session, invitation: Invitation, user: User) -> None:
    """Hace miembro al usuario con el rol de la invitación y la borra.

    Si ya era miembro (por ejemplo, con el script), conserva su rol.
    """
    if session.get(CompanyMembership, (invitation.company_id, user.id)) is None:
        session.add(CompanyMembership(company_id=invitation.company_id, user_id=user.id,
                                      role=invitation.role))
        activity.record(session, company_id=invitation.company_id, user_id=user.id,
                        action=Action.MEMBER_JOINED, target=user.display_name,
                        detail=invitation.role.value)
    session.delete(invitation)
    session.commit()


def _pending(session: Session, company_id: uuid.UUID, now: datetime,
             *conditions) -> list[PendingInvitation]:
    rows = session.execute(
        select(Invitation.id, Invitation.email, Invitation.role, User.display_name,
               Invitation.created_at, Invitation.expires_at)
        .outerjoin(User, User.id == Invitation.invited_by)
        .where(Invitation.company_id == company_id, *conditions)
        .order_by(Invitation.email))
    return [PendingInvitation(*row, expired=now >= row.expires_at) for row in rows]


def _now() -> datetime:
    return datetime.now(timezone.utc)
