"""Endpoints de indicadores del panel general (InsightFlow.md §7.1, D24)."""

from dataclasses import asdict
from datetime import date

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.indicators import (CoverageOut, EvolutionOut, EvolutionPoint,
                                    EvolutionSeriesOut, SummaryOut)
from app.services import indicators
from app.services.indicators import DEFINITIONS, Granularity

router = APIRouter(prefix="/companies/{company_id}/indicators", tags=["indicadores"])

# Un gráfico con más puntos no se lee; además limita el coste de la consulta.
MAX_POINTS = 1000


@router.get("", response_model=SummaryOut)
def get_summary(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep):
    """Indicadores de un periodo (ambas fechas incluidas) y comparación con el anterior."""
    result = or_422(lambda: indicators.summary(session, access=access, date_from=date_from,
                                                date_to=date_to))
    return SummaryOut(**asdict(result), definitions=DEFINITIONS)


@router.get("/coverage", response_model=CoverageOut)
def get_coverage(access: CompanyAccessDep, session: SessionDep):
    """Primer y último día con ventas confirmadas: el periodo con el que abre el panel (D27).

    Vacíos si la empresa aún no tiene ventas confirmadas."""
    return indicators.coverage(session, access=access)


@router.get("/evolution", response_model=EvolutionOut)
def get_evolution(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                  granularity: Granularity = Granularity.MONTH):
    """Ventas netas por día, semana o mes, en la zona horaria de la empresa."""
    check_points(date_from, date_to, granularity)
    series = or_422(lambda: indicators.evolution(session, access=access, date_from=date_from,
                                                  date_to=date_to, granularity=granularity))
    return EvolutionOut(
        granularity=granularity.value, definition=DEFINITIONS["evolution"],
        series=[EvolutionSeriesOut(currency=s.currency,
                                   points=[EvolutionPoint(period_start=start, net_sales=amount)
                                           for start, amount in s.points])
                for s in series])


def check_points(date_from: date, date_to: date, granularity: Granularity) -> None:
    """Una serie con más de MAX_POINTS puntos se rechaza con 422: no se lee y cuesta más."""
    if date_to >= date_from and \
            len(indicators.period_starts(date_from, date_to, granularity)) > MAX_POINTS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"el periodo tiene más de {MAX_POINTS} puntos con esta granularidad: "
                            "agrupa por semana o por mes, o acorta el periodo")


def or_422(compute):
    """Un ValueError del servicio (periodo al revés, clave no válida…) es un 422."""
    try:
        return compute()
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
