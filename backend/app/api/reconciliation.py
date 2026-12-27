"""Cuadrar con tu programa (D91). Calcula al pedirlo y no guarda nada."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.analysis import PlaceDep, or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.reconciliation import ReconciliationOut
from app.services import reconciliation

router = APIRouter(prefix="/companies/{company_id}/reconciliation", tags=["cuadrar"])


@router.get("", response_model=ReconciliationOut)
def reconcile(access: CompanyAccessDep, session: SessionDep, place: PlaceDep,
              currency: Annotated[str, Query(pattern="^[A-Z]{3}$")],
              date_from: date, date_to: date,
              total: Annotated[Decimal, Query(max_digits=18, decimal_places=4)],
              includes_tax: bool = True, includes_shipping: bool = False,
              after_returns: bool = True, after_discounts: bool = True,
              includes_other: bool = False):
    """Compara el total del programa de la tienda, con lo que se dice que incluye, con las
    ventas netas, y reparte la diferencia por los motivos que se pueden calcular."""
    options = reconciliation.Options(includes_tax, includes_shipping, after_returns,
                                     after_discounts, includes_other)
    return or_422(lambda: reconciliation.compare(
        session, access=access, currency=currency, date_from=date_from, date_to=date_to,
        total=total, options=options, place=place))
