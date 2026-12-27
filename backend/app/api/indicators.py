"""Endpoints de indicadores del panel general (InsightFlow.md §7.1, D24)."""

from dataclasses import asdict
from datetime import date

from fastapi import APIRouter

from app.api.analysis import PlaceDep, SavedDep, check_points, or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.indicators import (CoverageOut, EvolutionOut, EvolutionPoint,
                                    EvolutionSeriesOut, SummaryOut)
from app.services import indicators
from app.services.indicators import DEFINITIONS, Comparison, Granularity

router = APIRouter(prefix="/companies/{company_id}/indicators", tags=["indicadores"])

# Sin filtro, el panel lee los totales precalculados y es inmediato: no hace falta guardar
# sus respuestas. Con filtro por lugar recorre las líneas, y sí se guardan.


@router.get("", response_model=SummaryOut)
def get_summary(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                place: PlaceDep, saved: SavedDep, compare: Comparison = Comparison.PREVIOUS,
                compare_from: date | None = None, compare_to: date | None = None):
    """Indicadores de un periodo (ambas fechas incluidas) y comparación con el anterior; con
    `compare=year`, con las mismas fechas del año anterior (D74), y con `compare=custom`, con
    las de `compare_from` a `compare_to` (D86)."""
    def build() -> SummaryOut:
        result = indicators.summary(session, access=access, date_from=date_from, date_to=date_to,
                                    place=place, compare=compare, compare_from=compare_from,
                                    compare_to=compare_to)
        return SummaryOut(**asdict(result), definitions=DEFINITIONS)
    return saved.respond(build) if place else or_422(build)


@router.get("/coverage", response_model=CoverageOut)
def get_coverage(access: CompanyAccessDep, session: SessionDep):
    """Primer y último día con ventas confirmadas: el periodo con el que abre el panel (D27).

    Vacíos si la empresa aún no tiene ventas confirmadas."""
    return indicators.coverage(session, access=access)


@router.get("/evolution", response_model=EvolutionOut)
def get_evolution(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                  place: PlaceDep, saved: SavedDep, granularity: Granularity = Granularity.MONTH):
    """Ventas netas por día, semana o mes, en la zona horaria de la empresa."""
    check_points(date_from, date_to, granularity)

    def build() -> EvolutionOut:
        series = indicators.evolution(session, access=access, date_from=date_from,
                                      date_to=date_to, granularity=granularity, place=place)
        return EvolutionOut(
            granularity=granularity.value, definition=DEFINITIONS["evolution"],
            series=[EvolutionSeriesOut(
                currency=s.currency,
                points=[EvolutionPoint(period_start=start, net_sales=amount)
                        for start, amount in s.points]) for s in series])
    return saved.respond(build) if place else or_422(build)
