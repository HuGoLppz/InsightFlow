"""Lo que solo usa la pantalla «Hoy» (D125 a D127 y D131)."""

from datetime import date

from fastapi import APIRouter

from app.api.alerts import alert_out
from app.api.analysis import CompareDep, PlaceDep, SavedDep, check_points, or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.today import AttentionItemOut, AttentionOut, MoversOut, PaceOut
from app.services import alerts, attention, movers, pace
from app.services.indicators import Granularity

router = APIRouter(prefix="/companies/{company_id}/today", tags=["hoy"])


@router.get("/movers", response_model=MoversOut)
def get_movers(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
               place: PlaceDep, compare: CompareDep, saved: SavedDep):
    """Qué sube y qué baja en cada tienda: las categorías que más venden (o los productos, si no
    hay categorías), en todas las tiendas y en cada una. Sin `compare`, solo las ventas."""
    def build() -> MoversOut:
        found = movers.movers(session, access=access, date_from=date_from, date_to=date_to,
                              place=place, compare=compare)
        return MoversOut(date_from=found.date_from, date_to=found.date_to,
                         comparison=found.comparison, by_currency=found.by_currency,
                         definitions=movers.DEFINITIONS)
    return saved.respond(build)


@router.get("/pace", response_model=PaceOut)
def get_pace(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
             place: PlaceDep, compare: CompareDep):
    """Las ventas netas sumadas día a día, junto a las del otro periodo y, en un mes sin filtros,
    al objetivo de la empresa."""
    check_points(date_from, date_to, Granularity.DAY)
    found = or_422(lambda: pace.pace(session, access=access, date_from=date_from, date_to=date_to,
                                     place=place, compare=compare))
    return PaceOut(whole_month=found.whole_month, comparison=found.comparison,
                   by_currency=found.by_currency, definitions=pace.DEFINITIONS)


@router.get("/attention", response_model=AttentionOut)
def get_attention(access: CompanyAccessDep, session: SessionDep, place: PlaceDep, saved: SavedDep):
    """«Qué mirar esta semana»: un asunto por tipo, en un orden fijo (D126). No depende del
    periodo."""
    body = AttentionOut.model_validate_json(saved.respond(lambda: AttentionOut.model_validate(
        attention.attention(session, access=access, place=place))).body)
    standing = [] if place else alerts.list_alerts(session, access=access)
    if standing:
        body.items.insert(0, AttentionItemOut(kind="alert", count=len(standing),
                                              alert=alert_out(standing[0])))
    return body
