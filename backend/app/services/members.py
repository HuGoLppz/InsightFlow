"""Miembros de una empresa: quién tiene acceso y con qué rol (InsightFlow.md §5).

- Solo el propietario ve y gestiona los miembros (D45).
- Puede haber varios propietarios, pero nunca ninguno (D46): no se puede quitar
  ni cambiar el rol del último propietario, ni puede irse él mismo.
- Quitar a alguien no borra su cuenta: pierde el acceso a esta empresa en su
  siguiente petición, porque cada petición comprueba la pertenencia (access.py).

Cada cambio bloquea antes la fila de la empresa. Así dos cambios de miembros de
la misma empresa van de uno en uno, y dos propietarios que se quitan el rol el
uno al otro a la vez no pueden dejarla sin ninguno.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.i18n import N_, _
from app.models import Company, CompanyMembership, Role, User
from app.services import activity
from app.services.activity import Action
from app.services.access import CompanyAccess, Permission
from app.services.errors import Conflict, NotFound

LAST_OWNER = N_("la empresa se quedaría sin propietario: antes, haz propietario a otra persona "
              "de la empresa")
NOT_A_MEMBER = N_("esta persona no es miembro de la empresa")


@dataclass(frozen=True, slots=True)
class Member:
    user_id: uuid.UUID
    email: str
    display_name: str
    role: Role
    joined_at: datetime


def list_members(session: Session, *, access: CompanyAccess) -> list[Member]:
    """Los miembros de la empresa, por email. Solo el propietario."""
    access.require(Permission.MANAGE_MEMBERS)
    rows = session.execute(_members_query(access.company_id).order_by(User.email))
    return [Member(*row) for row in rows]


def change_role(session: Session, *, access: CompanyAccess, user_id: uuid.UUID,
                role: Role) -> Member:
    """Cambia el rol de un miembro. Solo el propietario."""
    access.require(Permission.MANAGE_MEMBERS)
    _lock_company(session, access.company_id)
    membership = _membership(session, access.company_id, user_id)
    if membership.role is Role.OWNER and role is not Role.OWNER:
        _keep_an_owner(session, access.company_id)
    if membership.role is not role:
        membership.role = role
        activity.record(session, company_id=access.company_id, user_id=access.user_id,
                        action=Action.MEMBER_ROLE_CHANGED,
                        target=session.get(User, user_id).display_name, detail=role.value)
    session.commit()
    return _member(session, access.company_id, user_id)


def remove_member(session: Session, *, access: CompanyAccess, user_id: uuid.UUID) -> None:
    """Quita a un miembro de la empresa. Solo el propietario."""
    access.require(Permission.MANAGE_MEMBERS)
    _remove(session, access, user_id, Action.MEMBER_REMOVED)


def leave(session: Session, *, access: CompanyAccess) -> None:
    """El usuario sale de la empresa. Cualquier miembro, salvo el último propietario."""
    _remove(session, access, access.user_id, Action.MEMBER_LEFT)


def _remove(session: Session, access: CompanyAccess, user_id: uuid.UUID, action: Action) -> None:
    company_id = access.company_id
    _lock_company(session, company_id)
    membership = _membership(session, company_id, user_id)
    if membership.role is Role.OWNER:
        _keep_an_owner(session, company_id)
    session.delete(membership)
    activity.record(session, company_id=company_id, user_id=access.user_id, action=action,
                    target=session.get(User, user_id).display_name)
    session.commit()


def _lock_company(session: Session, company_id: uuid.UUID) -> None:
    session.execute(select(Company.id).where(Company.id == company_id).with_for_update())


def _membership(session: Session, company_id: uuid.UUID, user_id: uuid.UUID) -> CompanyMembership:
    membership = session.get(CompanyMembership, (company_id, user_id), populate_existing=True)
    if membership is None:
        raise NotFound(_(NOT_A_MEMBER))
    return membership


def _keep_an_owner(session: Session, company_id: uuid.UUID) -> None:
    """Falla si el propietario que va a dejar de serlo es el único (D46)."""
    owners = session.scalar(
        select(func.count()).select_from(CompanyMembership)
        .where(CompanyMembership.company_id == company_id, CompanyMembership.role == Role.OWNER))
    if owners <= 1:
        raise Conflict(_(LAST_OWNER))


def _members_query(company_id: uuid.UUID):
    return (select(User.id, User.email, User.display_name, CompanyMembership.role,
                   CompanyMembership.created_at)
            .join(CompanyMembership, CompanyMembership.user_id == User.id)
            .where(CompanyMembership.company_id == company_id))


def _member(session: Session, company_id: uuid.UUID, user_id: uuid.UUID) -> Member:
    return Member(*session.execute(_members_query(company_id)
                                   .where(User.id == user_id)).one())
