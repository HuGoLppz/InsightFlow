"""Endpoints de los segmentos de clientes, calculados al pedirlos (D31 y D32)."""

from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.analysis import CompareDep, PlaceDep, SavedDep
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.segments import LimitationOut, SegmentedCustomerPage, SegmentsOut
from app.services import segmentation
from app.services.pagination import Direction
from app.services.segmentation import CustomerOrder

router = APIRouter(prefix="/companies/{company_id}/segments", tags=["segmentos"])


@router.get("", response_model=SegmentsOut)
def get_segments(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                 session: SessionDep, place: PlaceDep, saved: SavedDep):
    """Los segmentos de los clientes del RFM de un periodo y una moneda: cada grupo
    descrito y comparado con todos los clientes, con las limitaciones para leerlos."""
    def build() -> SegmentsOut:
        result = segmentation.segments(session, access=access, currency=currency,
                                       date_from=date_from, date_to=date_to, place=place)
        seg = result.segmentation
        names = segmentation.group_names(seg, currency) if seg else {}
        return SegmentsOut(
            currency=result.currency, available=result.available, reason=result.reason,
            k=seg and seg.k, customers=seg and seg.customers, silhouette=seg and seg.silhouette,
            stability=seg and seg.stability, overall=seg and seg.overall,
            groups=[asdict(g) | {"name": names[g.number]} for g in seg.groups] if seg else [],
            limitations=[LimitationOut(title=title, text=text)
                         for title, text in result.limitations],
            definitions=segmentation.DEFINITIONS)
    return saved.respond(build)


@router.get("/customers", response_model=SegmentedCustomerPage)
def list_customers(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                   session: SessionDep, place: PlaceDep, saved: SavedDep,
                   segment: Annotated[int | None, Query(ge=1)] = None,
                   order: CustomerOrder = CustomerOrder.NET_SALES,
                   limit: Annotated[int, Query(ge=1, le=1000)] = 100, cursor: str | None = None,
                   direction: Direction | None = None, compare: CompareDep = None):
    """Los clientes del RFM con su segmento, por defecto de más a menos ventas netas (D52);
    con `segment`, solo los de ese segmento. Por páginas: se envía como `cursor` el `next_cursor`."""
    def build() -> SegmentedCustomerPage:
        page = segmentation.segment_customers(
            session, access=access, currency=currency, date_from=date_from, date_to=date_to,
            segment=segment, order=order, limit=limit, after=cursor, place=place, direction=direction,
            compare=compare)
        other = compare.period(session, access, date_from, date_to) if compare else None
        return SegmentedCustomerPage(items=page.items, next_cursor=page.next_cursor, comparison=other)
    return saved.respond(build)
