"""Empresas de un usuario (InsightFlow.md §5).

Crear una empresa no necesita ningún permiso: cualquier usuario puede crear la suya y queda como
propietario, salvo que su periodo de prueba haya terminado (D94). Todo lo demás sobre una
empresa pasa por require_access (access.py).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.i18n import _
from app.models import Company, CompanyMembership, Role, User
from app.models.company import DEFAULT_TIMEZONE
from app.services import activity
from app.services.activity import Action
from app.services import saved_results, trial
from app.services.access import AccessDenied, CompanyAccess, Permission, permissions_for
from app.services.trial import Trial


@dataclass(frozen=True, slots=True)
class UserCompany:
    id: uuid.UUID
    name: str
    timezone: str
    week_start: int             # D114. 0 = lunes.
    year_start_month: int
    role: Role
    analysts_can_import: bool
    trial: Trial | None         # D94. None: la empresa no caduca.
    is_example: bool            # D92.

    @property
    def permissions(self) -> list[Permission]:
        """Lo que el usuario puede hacer en la empresa, en orden alfabético."""
        return sorted(permissions_for(self.role, analysts_can_import=self.analysts_can_import,
                                      trial_ended=self.trial is not None and self.trial.ended,
                                      example=self.is_example))


def list_user_companies(session: Session, *, user_id: uuid.UUID,
                        now: datetime | None = None) -> list[UserCompany]:
    """Las empresas de las que el usuario es miembro, con su rol, por nombre."""
    rows = session.execute(
        select(Company, CompanyMembership.role)
        .join(CompanyMembership, CompanyMembership.company_id == Company.id)
        .where(CompanyMembership.user_id == user_id,
               Company.delete_after.is_(None))     # Las que se están borrando, aparte (D61).
        .order_by(Company.name, Company.id))
    return [user_company(company, role, now=now) for company, role in rows]


def create_company(session: Session, *, user_id: uuid.UUID, name: str,
                   timezone: str = DEFAULT_TIMEZONE, now: datetime | None = None) -> UserCompany:
    """Crea una empresa con el usuario como propietario, en una sola transacción. Hereda la
    fecha en la que acaba su prueba, si está en una (D94)."""
    company = add_company(session, user_id=user_id, name=name, timezone=timezone, now=now)
    activity.record(session, company_id=company.id, user_id=user_id, action=Action.COMPANY_CREATED,
                    target=company.name)
    session.commit()
    return user_company(company, Role.OWNER, now=now)


def add_company(session: Session, *, user_id: uuid.UUID, name: str, timezone: str,
                is_example: bool = False, now: datetime | None = None) -> Company:
    """La empresa y su propietario, sin hacer commit."""
    trial_ends_at = session.scalar(select(User.trial_ends_at).where(User.id == user_id))
    if trial.has_ended(trial_ends_at, now=now):
        raise AccessDenied(_("tu periodo de prueba ha terminado: ya no puedes crear empresas"))
    company = Company(name=name, timezone=timezone, trial_ends_at=trial_ends_at,
                      is_example=is_example)
    session.add(company)
    session.flush()
    session.add(CompanyMembership(company_id=company.id, user_id=user_id, role=Role.OWNER))
    return company


def get_company(session: Session, *, access: CompanyAccess) -> UserCompany:
    # Con el ajuste de la base de datos, no el del acceso: puede acabar de cambiar.
    return user_company(session.get(Company, access.company_id), access.role)


def update_company(session: Session, *, access: CompanyAccess, name: str | None = None,
                   timezone: str | None = None, week_start: int | None = None,
                   year_start_month: int | None = None,
                   analysts_can_import: bool | None = None) -> UserCompany:
    """Cambia el nombre, la zona horaria, la semana o el año (D114) (owner o admin) y si los analistas pueden
    importar (solo owner, D49). Si no puede todo lo que pide, no cambia nada."""
    if any(value is not None for value in (name, timezone, week_start, year_start_month)):
        access.require(Permission.MANAGE_COMPANY)
    if analysts_can_import is not None:
        # D49: decide lo que pueden hacer las personas, como gestionar los miembros.
        access.require(Permission.MANAGE_MEMBERS)
    company = session.get(Company, access.company_id)
    changed = [field for field, value in (("name", name), ("timezone", timezone),
                                          ("week_start", week_start),
                                          ("year_start_month", year_start_month),
                                          ("analysts_can_import", analysts_can_import))
               if value is not None and value != getattr(company, field)]
    if name is not None:
        company.name = name
    if timezone is not None:
        company.timezone = timezone
        saved_results.forget(session, company.id)
    if week_start is not None:
        company.week_start = week_start
        saved_results.forget(session, company.id)
    if year_start_month is not None:
        company.year_start_month = year_start_month
    if analysts_can_import is not None:
        company.analysts_can_import = analysts_can_import
    if changed:
        activity.record(session, company_id=company.id, user_id=access.user_id,
                        action=Action.COMPANY_UPDATED, target=company.name, detail=",".join(changed))
    session.commit()
    return get_company(session, access=access)


def user_company(company: Company, role: Role, *, now: datetime | None = None) -> UserCompany:
    return UserCompany(id=company.id, name=company.name, timezone=company.timezone, role=role,
                       week_start=company.week_start, year_start_month=company.year_start_month,
                       analysts_can_import=company.analysts_can_import,
                       trial=trial.of(company.trial_ends_at, now=now),
                       is_example=company.is_example)
