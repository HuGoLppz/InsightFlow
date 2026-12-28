"""Endpoints de ventas por país y por región (InsightFlow.md §7.3, D36 y D56)."""

from dataclasses import asdict
from datetime import date

from fastapi import APIRouter

from app.api.analysis import CompareDep, SavedDep, check_points
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.geography import (CountriesOut, CountryEvolutionOut, RegionEvolutionOut,
                                   RegionsOut, SeriesPoint)
from app.services import geography
from app.services.indicators import Granularity

router = APIRouter(prefix="/companies/{company_id}/countries", tags=["países"])
regions_router = APIRouter(prefix="/companies/{company_id}/regions", tags=["regiones"])


@router.get("", response_model=CountriesOut)
def list_countries(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                   saved: SavedDep, compare: CompareDep = None):
    """Ventas netas, peso, pedidos y clientes de cada país del periodo, por moneda, de más a
    menos ventas."""
    def build() -> CountriesOut:
        result = geography.countries(session, access=access, date_from=date_from, date_to=date_to,
                                     compare=compare)
        return CountriesOut(**asdict(result), definitions=geography.DEFINITIONS)
    return saved.respond(build)


@router.get("/evolution", response_model=CountryEvolutionOut)
def get_evolution(currency: str, country: str, date_from: date, date_to: date,
                  access: CompanyAccessDep, session: SessionDep, saved: SavedDep,
                  granularity: Granularity = Granularity.MONTH):
    """Ventas netas de un país (su `key` en la lista) por día, semana o mes."""
    check_points(date_from, date_to, granularity)

    def build() -> CountryEvolutionOut:
        points = geography.country_evolution(
            session, access=access, currency=currency, country=country, date_from=date_from,
            date_to=date_to, granularity=granularity)
        return CountryEvolutionOut(
            currency=currency, country=country, granularity=granularity.value,
            points=[SeriesPoint(period_start=s, net_sales=a) for s, a in points])
    return saved.respond(build)


@regions_router.get("", response_model=RegionsOut)
def list_regions(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                 saved: SavedDep, compare: CompareDep = None):
    """Ventas netas, peso, pedidos y clientes de cada región del periodo, por moneda, de más a
    menos ventas."""
    def build() -> RegionsOut:
        result = geography.regions(session, access=access, date_from=date_from, date_to=date_to,
                                   compare=compare)
        return RegionsOut(**asdict(result), definitions=geography.REGION_DEFINITIONS)
    return saved.respond(build)


@regions_router.get("/evolution", response_model=RegionEvolutionOut)
def get_region_evolution(currency: str, country: str, region: str, date_from: date, date_to: date,
                         access: CompanyAccessDep, session: SessionDep, saved: SavedDep,
                         granularity: Granularity = Granularity.MONTH):
    """Ventas netas de una región (`country_key` y `key` en la lista) por día, semana o mes."""
    check_points(date_from, date_to, granularity)

    def build() -> RegionEvolutionOut:
        points = geography.region_evolution(
            session, access=access, currency=currency, country=country, region=region,
            date_from=date_from, date_to=date_to, granularity=granularity)
        return RegionEvolutionOut(
            currency=currency, country=country, region=region, granularity=granularity.value,
            points=[SeriesPoint(period_start=s, net_sales=a) for s, a in points])
    return saved.respond(build)
