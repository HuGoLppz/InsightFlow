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
from app.services import saved_results
from app.services.access import CompanyAccess, Permission, permissions_for


@dataclass(frozen=True, slots=True)
class UserCompany:
    id: uuid.UUID
    name: str
    timezone: str
    role: Role
    analysts_can_import: bool

    @property
    def permissions(self) -> list[Permission]:
        """Lo que el usuario puede hacer en la empresa, en orden alfabético."""
        return sorted(permissions_for(self.role, analysts_can_import=self.analysts_can_import))


def list_user_companies(session: Session, *, user_id: uuid.UUID) -> list[UserCompany]:
    """Las empresas de las que el usuario es miembro, con su rol, por nombre."""
    rows = session.execute(
        select(Company.id, Company.name, Company.timezone, CompanyMembership.role,
               Company.analysts_can_import)
        .join(CompanyMembership, CompanyMembership.company_id == Company.id)
        .where(CompanyMembership.user_id == user_id,
               Company.delete_after.is_(None))     # Las que se están borrando, aparte (D61).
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
    return _user_company(company, Role.OWNER)


def get_company(session: Session, *, access: CompanyAccess) -> UserCompany:
    # Con el ajuste de la base de datos, no el del acceso: puede acabar de cambiar.
    return _user_company(session.get(Company, access.company_id), access.role)


def update_company(session: Session, *, access: CompanyAccess, name: str | None = None,
                   timezone: str | None = None,
                   analysts_can_import: bool | None = None) -> UserCompany:
    """Cambia el nombre o la zona horaria (owner o admin) y si los analistas pueden
    importar (solo owner, D49). Si no puede todo lo que pide, no cambia nada."""
    if name is not None or timezone is not None:
        access.require(Permission.MANAGE_COMPANY)
    if analysts_can_import is not None:
        # D49: decide lo que pueden hacer las personas, como gestionar los miembros.
        access.require(Permission.MANAGE_MEMBERS)
    company = session.get(Company, access.company_id)
    if name is not None:
        company.name = name
    if timezone is not None:
        company.timezone = timezone
        saved_results.forget(session, company.id)
    if analysts_can_import is not None:
        company.analysts_can_import = analysts_can_import
    session.commit()
    return get_company(session, access=access)


def _user_company(company: Company, role: Role) -> UserCompany:
    return UserCompany(id=company.id, name=company.name, timezone=company.timezone, role=role,
                       analysts_can_import=company.analysts_can_import)
