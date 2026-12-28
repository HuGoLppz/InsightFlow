"""Endpoints de los objetivos de ventas (D89)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.analysis import or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.models import TargetScope
from app.schemas.targets import MonthProgressOut, TargetsIn, YearTargetsOut
from app.services import targets

router = APIRouter(prefix="/companies/{company_id}/targets", tags=["objetivos"])

Year = Annotated[int, Query(ge=2, le=9998)]


@router.get("", response_model=YearTargetsOut)
def get_year(access: CompanyAccessDep, session: SessionDep, year: Year | None = None,
             scope: TargetScope = TargetScope.COMPANY, key: str | None = None):
    """Los objetivos de un año (sin `year`, el de los últimos datos), por mes y moneda, y las
    monedas en las que se pueden fijar. Los de la empresa o, con `scope` y `key`, los de una
    tienda o un vendedor (D122)."""
    return or_422(lambda: targets.of_year(session, access=access, year=year, scope=scope, key=key))


@router.put("", response_model=YearTargetsOut)
def put_year(data: TargetsIn, access: CompanyAccessDep, session: SessionDep):
    """Guarda los doce meses de un año en una moneda. Propietario y administradores."""
    or_422(lambda: targets.save_year(
        session, access=access, year=data.year, currency=data.currency, amounts=data.amounts,
        scope=data.scope, key=data.key))
    return targets.of_year(session, access=access, year=data.year, scope=data.scope, key=data.key)


@router.get("/progress", response_model=MonthProgressOut)
def get_progress(access: CompanyAccessDep, session: SessionDep, month: date | None = None):
    """Cuánto se lleva del objetivo de un mes (cualquier día suyo). Sin `month`, el del último
    día con ventas. Solo las monedas con objetivo."""
    return or_422(lambda: targets.progress(session, access=access, month=month))
