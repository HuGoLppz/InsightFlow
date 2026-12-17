"""Endpoints del RFM: recencia, frecuencia y valor de los clientes (D28)."""

from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.rfm import CustomerRfmPage, RfmSummaryOut
from app.services import rfm

router = APIRouter(prefix="/companies/{company_id}/rfm", tags=["rfm"])


@router.get("", response_model=RfmSummaryOut)
def get_summary(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep):
    """RFM de un periodo (ambas fechas incluidas), por moneda: cuántos clientes entran,
    cuántos y qué ventas quedan fuera, y cuántos clientes tienen cada puntuación."""
    result = _or_422(lambda: rfm.summary(session, access=access, date_from=date_from,
                                         date_to=date_to))
    return RfmSummaryOut(**asdict(result), definitions=rfm.DEFINITIONS)


@router.get("/customers", response_model=CustomerRfmPage)
def list_customers(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                   session: SessionDep, limit: Annotated[int, Query(ge=1, le=1000)] = 100,
                   cursor: str | None = None):
    """Los clientes del RFM de una moneda, con sus medidas y puntuaciones, por orden de
    identificador.

    Por páginas: para la siguiente, se envía como `cursor` el `next_cursor` recibido."""
    page = _or_422(lambda: rfm.customers(session, access=access, currency=currency,
                                         date_from=date_from, date_to=date_to, limit=limit,
                                         after=cursor))
    return CustomerRfmPage(items=page.items, next_cursor=page.next_cursor)


def _or_422(compute):
    try:
        return compute()
    except ValueError as exc:      # Periodo al revés o cursor no válido.
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
