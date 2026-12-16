"""Empresas de un usuario (InsightFlow.md §5).

Crear una empresa no necesita ningún permiso: cualquier usuario puede crear la
suya y queda como propietario. Todo lo demás sobre una empresa pasa por
require_access (access.py).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, CompanyMembership, Role
from app.models.company import DEFAULT_TIMEZONE
from app.services.access import CompanyAccess, Permission


@dataclass(frozen=True, slots=True)
class UserCompany:
    id: uuid.UUID
    name: str
    timezone: str
    role: Role


def list_user_companies(session: Session, *, user_id: uuid.UUID) -> list[UserCompany]:
    """Las empresas de las que el usuario es miembro, con su rol, por nombre."""
    rows = session.execute(
        select(Company.id, Company.name, Company.timezone, CompanyMembership.role)
        .join(CompanyMembership, CompanyMembership.company_id == Company.id)
        .where(CompanyMembership.user_id == user_id)
        .order_by(Company.name, Company.id))
    return [UserCompany(*row) for row in rows]


def create_company(session: Session, *, user_id: uuid.UUID, name: str,
                   timezone: str = DEFAULT_TIMEZONE) -> UserCompany:
    """Crea una empresa con el usuario como propietario, en una sola transacción."""
    company = Company(name=name, timezone=timezone)
    session.add(company)
    session.flush()
    session.add(CompanyMembership(company_id=company.id, user_id=user_id, role=Role.OWNER))
    session.commit()
    return UserCompany(id=company.id, name=company.name, timezone=company.timezone,
                       role=Role.OWNER)


def get_company(session: Session, *, access: CompanyAccess) -> UserCompany:
    company = session.get(Company, access.company_id)
    return UserCompany(id=company.id, name=company.name, timezone=company.timezone,
                       role=access.role)


def update_company(session: Session, *, access: CompanyAccess, name: str | None = None,
                   timezone: str | None = None) -> UserCompany:
    """Cambia el nombre o la zona horaria. Requiere gestionar la empresa (owner o admin)."""
    access.require(Permission.MANAGE_COMPANY)
    company = session.get(Company, access.company_id)
    if name is not None:
        company.name = name
    if timezone is not None:
        company.timezone = timezone
    session.commit()
    return get_company(session, access=access)
