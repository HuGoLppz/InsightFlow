"""Endpoints de devoluciones, anulaciones y descuentos (IMPROVEMENTS.md, mejora 11; D78)."""

from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.analysis import PlaceDep, SavedDep, check_points
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.returns import (CategoryReturnsList, CategoryReturnsOut, ProductReturnsOut,
                                 ProductReturnsPage, PromotionsOut, ReturnsEvolutionOut, ReturnsOut,
                                 ReturnsPointOut)
from app.services import margins, promotions, returns
from app.services.indicators import Granularity
from app.services.pagination import Direction
from app.services.returns import ReturnOrder

router = APIRouter(prefix="/companies/{company_id}/returns", tags=["devoluciones"])


@router.get("", response_model=ReturnsOut)
def get_summary(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                place: PlaceDep, saved: SavedDep):
    """Por moneda: cuánto se vende, se devuelve, se anula y se descuenta, y la tasa."""
    def build() -> ReturnsOut:
        result = returns.summary(session, access=access, date_from=date_from, date_to=date_to,
                                 place=place)
        return ReturnsOut(**asdict(result), definitions=returns.DEFINITIONS)
    return saved.respond(build)


@router.get("/evolution", response_model=ReturnsEvolutionOut)
def get_evolution(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                  session: SessionDep, place: PlaceDep, saved: SavedDep,
                  granularity: Granularity = Granularity.MONTH):
    """Las mismas cifras de una moneda por día, semana o mes."""
    check_points(date_from, date_to, granularity)

    def build() -> ReturnsEvolutionOut:
        points = returns.evolution(
            session, access=access, currency=currency, date_from=date_from, date_to=date_to,
            granularity=granularity, place=place)
        return ReturnsEvolutionOut(currency=currency, granularity=granularity.value,
                                   points=[ReturnsPointOut.model_validate(p) for p in points])
    return saved.respond(build)


@router.get("/products", response_model=ProductReturnsPage)
def list_products(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                  session: SessionDep, place: PlaceDep, saved: SavedDep,
                  order: ReturnOrder = ReturnOrder.AMOUNT,
                  limit: Annotated[int, Query(ge=1, le=500)] = 50, cursor: str | None = None,
                  direction: Direction | None = None):
    """Los productos con algo devuelto, anulado o descontado en el precio: de más a menos
    importe devuelto y anulado, tasa o descuento. Por páginas."""
    def build() -> ProductReturnsPage:
        page = returns.products(
            session, access=access, currency=currency, date_from=date_from, date_to=date_to,
            order=order, place=place, limit=limit, after=cursor, direction=direction)
        return ProductReturnsPage(
            items=[ProductReturnsOut.model_validate(item) for item in page.items],
            next_cursor=page.next_cursor)
    return saved.respond(build)


@router.get("/categories", response_model=CategoryReturnsList)
def list_categories(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                    session: SessionDep, place: PlaceDep, saved: SavedDep):
    """Las mismas cifras de cada categoría, de más a menos devuelto y anulado."""
    def build() -> CategoryReturnsList:
        items = returns.categories(session, access=access, currency=currency, date_from=date_from,
                                   date_to=date_to, place=place)
        return CategoryReturnsList(
            currency=currency, categories=[CategoryReturnsOut.model_validate(i) for i in items])
    return saved.respond(build)


@router.get("/promotions", response_model=PromotionsOut)
def list_promotions(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                    place: PlaceDep, saved: SavedDep):
    """Cada cupón o promoción, por moneda: en cuántos pedidos se usó, cuánto se descontó y las
    ventas netas de esos pedidos enteros. Un pedido con dos cuenta en las dos: no se suman."""
    def build() -> PromotionsOut:
        result = promotions.summary(session, access=access, date_from=date_from, date_to=date_to,
                                    place=place)
        with_margin = any(p.margin for block in result.by_currency for p in block.promotions)
        return PromotionsOut(**asdict(result), definitions=promotions.DEFINITIONS
                             | margins.definitions(with_margin))
    return saved.respond(build)
