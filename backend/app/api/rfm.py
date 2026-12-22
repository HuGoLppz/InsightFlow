"""Endpoints del RFM: recencia, frecuencia y valor de los clientes (D28)."""

from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.analysis import PlaceDep, SavedDep
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.rfm import CustomerDistributionOut, CustomerRfmPage, RfmSummaryOut
from app.services import customer_distribution, rfm

router = APIRouter(prefix="/companies/{company_id}/rfm", tags=["rfm"])


@router.get("", response_model=RfmSummaryOut)
def get_summary(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                place: PlaceDep, saved: SavedDep):
    """RFM de un periodo (ambas fechas incluidas), por moneda: cuántos clientes entran,
    cuántos y qué ventas quedan fuera, y cuántos clientes tienen cada puntuación."""
    def build() -> RfmSummaryOut:
        result = rfm.summary(session, access=access, date_from=date_from, date_to=date_to,
                             place=place)
        return RfmSummaryOut(**asdict(result), definitions=rfm.DEFINITIONS)
    return saved.respond(build)


@router.get("/customers", response_model=CustomerRfmPage)
def list_customers(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                   session: SessionDep, place: PlaceDep, saved: SavedDep,
                   limit: Annotated[int, Query(ge=1, le=1000)] = 100, cursor: str | None = None):
    """Los clientes del RFM de una moneda, con sus medidas y puntuaciones, por orden de
    identificador.

    Por páginas: para la siguiente, se envía como `cursor` el `next_cursor` recibido."""
    def build() -> CustomerRfmPage:
        page = rfm.customers(session, access=access, currency=currency, date_from=date_from,
                             date_to=date_to, limit=limit, after=cursor, place=place)
        return CustomerRfmPage(items=page.items, next_cursor=page.next_cursor)
    return saved.respond(build)


@router.get("/distribution", response_model=CustomerDistributionOut)
def get_distribution(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                     session: SessionDep, place: PlaceDep, saved: SavedDep):
    """Cómo se reparten los clientes del RFM de una moneda: su valor, en 10 grupos iguales
    (D50), y su actividad, por pedidos y por días desde la última compra (D51)."""
    def build() -> CustomerDistributionOut:
        result = customer_distribution.distribution(
            session, access=access, currency=currency, date_from=date_from, date_to=date_to,
            place=place)
        return CustomerDistributionOut(
            currency=result.currency, available=result.available, reason=result.reason,
            customers=result.customers, **asdict(result.distribution),
            definitions=customer_distribution.DEFINITIONS)
    return saved.respond(build)
