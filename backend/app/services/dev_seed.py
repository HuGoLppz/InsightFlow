"""Datos de desarrollo: el usuario de desarrollo y una empresa suya (D21 y D33).

Crea el usuario con la contraseña de .env, para entrar en la aplicación en local,
y una empresa de la que es propietario. Se puede ejecutar tantas veces como se
quiera: la segunda vez no crea nada. A un usuario sin contraseña (de antes del
login) le pone la de .env; una que ya tiene no la cambia, por si se cambió en la
aplicación.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, CompanyMembership, Role, User
from app.services import auth

DEMO_COMPANY_NAME = "Empresa de demostración"


@dataclass(frozen=True, slots=True)
class DevSeed:
    user_id: uuid.UUID
    company_id: uuid.UUID


def seed_dev_data(session: Session, *, email: str, password: str) -> DevSeed:
    user = session.scalar(select(User).where(User.email == auth.normalize_email(email)))
    if user is None:
        user = auth.create_user(session, email=email, display_name="Usuario de desarrollo",
                                password=password)
    elif user.password_hash is None:
        auth.set_password(session, user, password)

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
