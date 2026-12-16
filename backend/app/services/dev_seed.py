"""Datos de desarrollo (D21): el usuario como el que actúa la API y una empresa suya.

Mientras no haya login, la API necesita un usuario existente. Esta función lo
crea, junto con una empresa de la que es propietario, y se puede ejecutar
tantas veces como se quiera: la segunda vez no crea nada.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, CompanyMembership, Role, User

DEMO_COMPANY_NAME = "Empresa de demostración"


@dataclass(frozen=True, slots=True)
class DevSeed:
    user_id: uuid.UUID
    company_id: uuid.UUID


def seed_dev_data(session: Session, *, email: str) -> DevSeed:
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, display_name="Usuario de desarrollo")
        session.add(user)
        session.flush()

    company_id = session.scalar(
        select(Company.id)
        .join(CompanyMembership, CompanyMembership.company_id == Company.id)
        .where(CompanyMembership.user_id == user.id, CompanyMembership.role == Role.OWNER,
               Company.name == DEMO_COMPANY_NAME))
    if company_id is None:
        company = Company(name=DEMO_COMPANY_NAME)
        session.add(company)
        session.flush()
        session.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.OWNER))
        company_id = company.id

    session.commit()
    return DevSeed(user_id=user.id, company_id=company_id)
