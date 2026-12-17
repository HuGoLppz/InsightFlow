"""Datos de las pruebas de punta a punta (T34).

Los lee scripts/e2e_backend.py de frontend/e2e/seed.json, el mismo archivo con el
que las pruebas de Playwright entran en la aplicación: los usuarios, sus empresas
y la contraseña solo están escritos en un sitio. Cada usuario es propietario de
su empresa y no tiene acceso a las demás, para probar el aislamiento.

Se crean en la base de datos de tests recién reconstruida: no comprueba si ya
existen.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import Company, CompanyMembership, Role
from app.services import auth


def seed_e2e_data(session: Session, seed: dict[str, Any]) -> None:
    for entry in seed["users"]:
        user = auth.create_user(session, email=entry["email"], display_name=entry["display_name"],
                                password=seed["password"])
        data = entry["company"]
        company = Company(id=uuid.UUID(data["id"]), name=data["name"], timezone=data["timezone"])
        session.add(company)
        session.flush()
        session.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.OWNER))
    session.commit()
