"""La ficha de un cliente (D73), los que se están perdiendo (D76) y lo que dejan de comprar los demás (D121). El identificador va como parámetro: puede llevar «/»."""

from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.analysis import PlaceDep, SavedDep, check_points
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.customers import (CustomerDetailOut, CustomerDocumentOut, CustomerDocumentPage,
                                   CustomerRhythmOut, CustomerSegmentOut, DecliningPageOut,
                                   DroppedPageOut, LapsingCustomerOut, LapsingPageOut)
from app.schemas.geography import SeriesPoint
from app.schemas.indicators import CurrencyIndicatorsOut
from app.schemas.products import ProductPage
from app.models import CodeKind
from app.services import buying_less, customer_detail, lapsing, merges, products, segmentation
from app.services.buying_less import DecliningOrder, DroppedOrder
from app.services.customer_detail import DocumentOrder
from app.services.indicators import Granularity
from app.services.lapsing import LapsingOrder
from app.services.pagination import Direction
from app.services.products import ProductOrder

router = APIRouter(prefix="/companies/{company_id}/customers", tags=["clientes"])


def _asked(access: CompanyAccessDep, place: PlaceDep,
           customer: Annotated[str, Query(min_length=1)], currency: str, date_from: date,
           date_to: date) -> dict:
    """Lo que piden todas: qué cliente, en qué moneda, periodo y lugar."""
    return {"access": access, "customer": customer, "currency": currency,
            "date_from": date_from, "date_to": date_to, "place": place}


def _of_main(session: SessionDep, asked: dict) -> dict:
    """Si el código está unido a otro (D118), el cliente es el principal. Se mira al calcular, y no
    antes, para no guardar la respuesta de una unión que acaba de cambiar."""
    return asked | {"customer": merges.main_code(session, asked["access"], CodeKind.CUSTOMER,
                                                 asked["customer"])}


AskedDep = Annotated[dict, Depends(_asked)]
PageLimit = Annotated[int, Query(ge=1, le=500)]


@router.get("/lapsing", response_model=LapsingPageOut)
def list_lapsing(currency: str, access: CompanyAccessDep, place: PlaceDep, session: SessionDep,
                 saved: SavedDep, limit: PageLimit = 20, cursor: str | None = None,
                 order: LapsingOrder = LapsingOrder.NET_SALES, direction: Direction | None = None):
    """Los clientes que compraban con regularidad y han dejado de hacerlo (D76); sin elegir
    orden, de más a menos ventas netas. Mira toda la historia, no un periodo. Por páginas."""
    def build() -> LapsingPageOut:
        page = lapsing.customers(session, access=access, currency=currency, place=place,
                                 limit=limit, after=cursor, order=order, direction=direction)
        return LapsingPageOut(
            last_day=page.last_day, total=page.total, next_cursor=page.next_cursor,
            items=[LapsingCustomerOut.model_validate(item) for item in page.items],
            definitions=lapsing.DEFINITIONS)
    return saved.respond(build)


@router.get("/declining", response_model=DecliningPageOut)
def list_declining(currency: str, access: CompanyAccessDep, place: PlaceDep, session: SessionDep,
                   saved: SavedDep, limit: PageLimit = 20, cursor: str | None = None,
                   order: DecliningOrder = DecliningOrder.CHANGE,
                   direction: Direction | None = None):
    """Los clientes que siguen comprando, pero al menos un 30 % menos en los últimos 3 meses que en
    los mismos del año anterior (D121). Sin elegir orden, primero la mayor caída. Por páginas."""
    def build() -> DecliningPageOut:
        page = buying_less.declining(session, access=access, currency=currency, place=place,
                                     limit=limit, after=cursor, order=order, direction=direction)
        return DecliningPageOut(**asdict(page), definitions=buying_less.DECLINING_DEFINITIONS)
    return saved.respond(build)


@router.get("/dropped-products", response_model=DroppedPageOut)
def list_dropped_products(currency: str, access: CompanyAccessDep, place: PlaceDep,
                          session: SessionDep, saved: SavedDep,
                          customer: Annotated[str | None, Query(min_length=1)] = None,
                          limit: PageLimit = 20, cursor: str | None = None,
                          order: DroppedOrder = DroppedOrder.NET_SALES,
                          direction: Direction | None = None):
    """Los productos que un cliente compraba con regularidad y ha dejado de pedir, aunque siga
    comprando otros (D121): los de todos, o los de `customer`. Por páginas."""
    def build() -> DroppedPageOut:
        who = customer and merges.main_code(session, access, CodeKind.CUSTOMER, customer)     # D118.
        page = buying_less.dropped_products(
            session, access=access, currency=currency, customer=who, place=place, limit=limit,
            after=cursor, order=order, direction=direction)
        return DroppedPageOut(**asdict(page), definitions=buying_less.DROPPED_DEFINITIONS)
    return saved.respond(build)


@router.get("/detail", response_model=CustomerDetailOut)
def get_detail(asked: AskedDep, session: SessionDep, saved: SavedDep,
               granularity: Granularity = Granularity.MONTH):
    """Ventas netas, pedidos, unidades, última compra y evolución de un cliente."""
    check_points(asked["date_from"], asked["date_to"], granularity)

    def build() -> CustomerDetailOut:
        who = _of_main(session, asked)
        result = customer_detail.detail(session, **who, granularity=granularity)
        return CustomerDetailOut(
            customer_ref=who["customer"], currency=asked["currency"],
            currencies=result.currencies, date_from=asked["date_from"], date_to=asked["date_to"],
            indicators=CurrencyIndicatorsOut.model_validate(result.indicators),
            first_purchase=result.first_purchase, last_purchase=result.last_purchase,
            recency_days=result.recency_days, granularity=granularity.value,
            points=[SeriesPoint(period_start=start, net_sales=net) for start, net in result.points],
            definitions=customer_detail.DEFINITIONS)
    return saved.respond(build)


@router.get("/documents", response_model=CustomerDocumentPage)
def list_documents(asked: AskedDep, session: SessionDep, saved: SavedDep, limit: PageLimit = 20,
                   cursor: str | None = None, order: DocumentOrder = DocumentOrder.DATE,
                   direction: Direction | None = None):
    """Los pedidos y las devoluciones de un cliente, del más reciente al más antiguo. Por páginas."""
    def build() -> CustomerDocumentPage:
        page = customer_detail.documents(session, **_of_main(session, asked), limit=limit, after=cursor,
                                         order=order, direction=direction)
        return CustomerDocumentPage(
            items=[CustomerDocumentOut.model_validate(item) for item in page.items],
            next_cursor=page.next_cursor)
    return saved.respond(build)


@router.get("/products", response_model=ProductPage)
def list_products(asked: AskedDep, session: SessionDep, saved: SavedDep, limit: PageLimit = 20,
                  cursor: str | None = None, order: ProductOrder = ProductOrder.NET_SALES,
                  direction: Direction | None = None):
    """Los productos de un cliente, de más a menos ventas netas. Por páginas."""
    def build() -> ProductPage:
        page = products.ranking(session, **_of_main(session, asked), limit=limit, after=cursor, order=order,
                                direction=direction)
        return ProductPage(items=page.items, next_cursor=page.next_cursor)
    return saved.respond(build)


@router.get("/segment", response_model=CustomerSegmentOut)
def get_segment(asked: AskedDep, session: SessionDep, saved: SavedDep):
    """La fila de un cliente en la lista de «Clientes»: sus puntuaciones y su segmento."""
    def build() -> CustomerSegmentOut:
        customer, group, reason = segmentation.customer_segment(session, **_of_main(session, asked))
        return CustomerSegmentOut(customer=customer, group=group, reason=reason)
    return saved.respond(build)


@router.get("/rhythm", response_model=CustomerRhythmOut)
def get_rhythm(customer: Annotated[str, Query(min_length=1)], currency: str,
               access: CompanyAccessDep, place: PlaceDep, session: SessionDep, saved: SavedDep):
    """Cada cuánto compra un cliente, cuánto hace de la última vez y si es normal en él (D132).
    Mira toda la historia, no un periodo."""
    def build() -> CustomerRhythmOut:
        who = merges.main_code(session, access, CodeKind.CUSTOMER, customer)
        found = lapsing.rhythm(session, access=access, customer=who, currency=currency, place=place)
        return CustomerRhythmOut(**asdict(found), definitions=lapsing.RHYTHM_DEFINITIONS)
    return saved.respond(build)
