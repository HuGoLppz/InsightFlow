"""El periodo de prueba de las cuentas que se crean desde la web (D94).

La fecha se guarda en la cuenta y la hereda cada empresa que crea: crear otra no empieza de
cero, y vale también para sus invitados. Sin fecha (NULL) no hay prueba y no caduca nada: las
cuentas y empresas de siempre, y las que crea scripts/users.py.

Al acabar, la empresa queda en solo consulta: el freno está en access.py, donde se calculan
los permisos.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Company, CompanyMembership, Role, User

LENGTH = timedelta(days=30)
MAX_EXTENSION_DAYS = 3650


@dataclass(frozen=True, slots=True)
class Trial:
    ends_at: datetime
    days_left: int      # El último día cuenta como 1; al acabar, 0.

    @property
    def ended(self) -> bool:
        return self.days_left == 0


def of(ends_at: datetime | None, *, now: datetime | None = None) -> Trial | None:
    if ends_at is None:
        return None
    left = ends_at - (now or _now())
    return Trial(ends_at=ends_at, days_left=max(0, math.ceil(left / timedelta(days=1))))


def has_ended(ends_at: datetime | None, *, now: datetime | None = None) -> bool:
    trial = of(ends_at, now=now)
    return trial is not None and trial.ended


def extend(session: Session, user: User, *, days: int, now: datetime | None = None) -> datetime:
    """Da más días a la cuenta y a las empresas en prueba de las que es propietaria. Hace commit.

    Se suman a los que le quedan o, si ya había acabado, se cuentan desde hoy."""
    if not 1 <= days <= MAX_EXTENSION_DAYS:
        raise ValueError(f"los días tienen que estar entre 1 y {MAX_EXTENSION_DAYS}")   # i18n: no (scripts/users.py)
    if user.trial_ends_at is None:
        raise ValueError(f"{user.email} no está en prueba: su cuenta no caduca")   # i18n: no (scripts/users.py)
    ends_at = max(user.trial_ends_at, now or _now()) + timedelta(days=days)
    user.trial_ends_at = ends_at
    session.execute(_trial_companies_of(user)
                    .values(trial_ends_at=func.greatest(Company.trial_ends_at, ends_at)))
    session.commit()
    return ends_at


def remove_limit(session: Session, user: User) -> None:
    """La cuenta y las empresas en prueba de las que es propietaria dejan de caducar. Hace commit."""
    if user.trial_ends_at is None:
        raise ValueError(f"{user.email} no está en prueba: su cuenta no caduca")   # i18n: no (scripts/users.py)
    user.trial_ends_at = None
    session.execute(_trial_companies_of(user).values(trial_ends_at=None))
    session.commit()


def _trial_companies_of(user: User):
    # Solo las que tienen fecha: a una empresa que no caduca no se le pone.
    owned = select(CompanyMembership.company_id).where(CompanyMembership.user_id == user.id,
                                                       CompanyMembership.role == Role.OWNER)
    return (update(Company).where(Company.id.in_(owned), Company.trial_ends_at.is_not(None))
            .execution_options(synchronize_session="fetch"))


def _now() -> datetime:
    return datetime.now(timezone.utc)
