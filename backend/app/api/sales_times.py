"""Endpoint de «Horarios»: qué días y a qué horas se vende (D81)."""

from dataclasses import asdict
from datetime import date

from fastapi import APIRouter

from app.api.analysis import PlaceDep, SavedDep
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.sales_times import SalesTimesOut
from app.services import sales_times

router = APIRouter(prefix="/companies/{company_id}/sales-times", tags=["horarios"])


@router.get("", response_model=SalesTimesOut)
def get_sales_times(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                    place: PlaceDep, saved: SavedDep):
    """Ventas netas y pedidos por día de la semana y hora, con su media por día de calendario."""
    def build() -> SalesTimesOut:
        result = sales_times.sales_times(session, access=access, date_from=date_from,
                                         date_to=date_to, place=place)
        return SalesTimesOut(**asdict(result), definitions=sales_times.DEFINITIONS)
    return saved.respond(build)
