"""Endpoint del resumen de impuestos para la gestoría (IMPROVEMENTS.md, mejora 39; D101). Su
descarga está con las demás, en exports.py."""

from datetime import date

from fastapi import APIRouter

from app.api.analysis import PlaceDep, SavedDep
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.taxes import CurrencyTaxesOut, TaxesOut
from app.services import taxes
from app.services.taxes import TaxGranularity

router = APIRouter(prefix="/companies/{company_id}/taxes", tags=["impuestos"])


@router.get("", response_model=TaxesOut)
def get_taxes(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
              place: PlaceDep, saved: SavedDep,
              granularity: TaxGranularity = TaxGranularity.MONTH):
    """Por moneda y por mes o trimestre: base, impuesto y total de cada país y tipo, y aparte las
    ventas sin impuesto indicado."""
    def build() -> TaxesOut:
        found = taxes.summary(session, access=access, date_from=date_from, date_to=date_to,
                              granularity=granularity, place=place)
        return TaxesOut(timezone=found.timezone, date_from=found.date_from, date_to=found.date_to,
                        granularity=found.granularity.value, definitions=taxes.DEFINITIONS,
                        by_currency=[CurrencyTaxesOut.model_validate(c) for c in found.by_currency])
    return saved.respond(build)
