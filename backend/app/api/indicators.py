"""Endpoints de indicadores del panel general (InsightFlow.md §7.1, D24)."""

from dataclasses import asdict
from datetime import date
from decimal import Decimal

from fastapi import APIRouter

from app.api.analysis import PlaceDep, SavedDep, check_points, or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.margins import MarginOut
from app.schemas.indicators import (CoverageOut, CurrencyMarginOut, EvolutionOut, EvolutionPoint,
                                    EvolutionSeriesOut, SummaryOut)
from app.schemas.forecast import ForecastOut
from app.schemas.why_changed import WhyChangedOut
from app.services import forecast, indicators, margins, why_changed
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
        present = margins.has_costs(session, access)
        return SummaryOut(**asdict(result),
                          margins=_margins(session, access, result, place) if present else None,
                          definitions=DEFINITIONS | margins.definitions(present))
    return saved.respond(build) if place else or_422(build)


@router.get("/why", response_model=WhyChangedOut)
def get_why(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
            place: PlaceDep, saved: SavedDep, compare: Comparison = Comparison.PREVIOUS,
            compare_from: date | None = None, compare_to: date | None = None):
    """Por qué han cambiado las ventas frente al otro periodo (D108): el reparto entre pedidos e
    importe medio, y qué productos, categorías, tiendas y países suman y restan más."""
    def build() -> WhyChangedOut:
        result = why_changed.why_changed(
            session, access=access, date_from=date_from, date_to=date_to, place=place,
            compare=compare, compare_from=compare_from, compare_to=compare_to)
        return WhyChangedOut(**asdict(result), definitions=why_changed.DEFINITIONS)
    return saved.respond(build)


@router.get("/forecast", response_model=ForecastOut)
def get_forecast(access: CompanyAccessDep, session: SessionDep, place: PlaceDep,
                 saved: SavedDep):
    """Estimación de las ventas netas de los 3 meses que siguen al último completo (D112), por
    moneda, con su margen. No depende del periodo elegido."""
    def build() -> ForecastOut:
        found = forecast.forecast(session, access=access, place=place)
        return ForecastOut(by_currency=[asdict(f) for f in found],
                           definitions=forecast.DEFINITIONS)
    return saved.respond(build)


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
        costs = (margins.evolution(session, access=access, date_from=date_from, date_to=date_to,
                                   granularity=granularity, place=place)
                 if margins.has_costs(session, access) else None)

        def margin_at(currency, start):
            if costs is None:
                return None
            return costs.get((currency, start)) or margins.margin_of(Decimal(0), Decimal(0),
                                                                     Decimal(0), 0)
        return EvolutionOut(
            granularity=granularity.value, definition=DEFINITIONS["evolution"],
            series=[EvolutionSeriesOut(
                currency=s.currency,
                points=[EvolutionPoint(period_start=start, net_sales=amount,
                                       margin=_out(margin_at(s.currency, start)))
                        for start, amount in s.points]) for s in series])
    return saved.respond(build) if place else or_422(build)


def _margins(session, access, result: indicators.IndicatorSummary,
             place) -> list[CurrencyMarginOut]:
    """El margen de cada moneda del periodo y, si se compara, del otro."""
    def of(period) -> dict:
        return margins.of_period(session, access=access, date_from=period.date_from,
                                 date_to=period.date_to, place=place)
    current, previous = of(result.current), of(result.previous) if result.previous else {}
    none = margins.margin_of(Decimal(0), Decimal(0), Decimal(0), 0)
    return [CurrencyMarginOut(
        currency=block.currency, current=_out(current.get(block.currency, none)),
        previous=_out(previous.get(block.currency)))
        for block in result.current.by_currency]


def _out(margin: margins.Margin | None) -> MarginOut | None:
    return None if margin is None else MarginOut.model_validate(margin)
