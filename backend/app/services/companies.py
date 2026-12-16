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


@dataclass(frozen=True, slots=True)
class UserCompany:
    id: uuid.UUID
    name: str
    role: Role


def list_user_companies(session: Session, *, user_id: uuid.UUID) -> list[UserCompany]:
    """Las empresas de las que el usuario es miembro, con su rol, por nombre."""
    rows = session.execute(
        select(Company.id, Company.name, CompanyMembership.role)
        .join(CompanyMembership, CompanyMembership.company_id == Company.id)
        .where(CompanyMembership.user_id == user_id)
        .order_by(Company.name, Company.id))
    return [UserCompany(id=id_, name=name, role=role) for id_, name, role in rows]


def create_company(session: Session, *, user_id: uuid.UUID, name: str) -> UserCompany:
    """Crea una empresa con el usuario como propietario, en una sola transacción."""
    company = Company(name=name)
    session.add(company)
    session.flush()
    session.add(CompanyMembership(company_id=company.id, user_id=user_id, role=Role.OWNER))
    session.commit()
    return UserCompany(id=company.id, name=company.name, role=Role.OWNER)
