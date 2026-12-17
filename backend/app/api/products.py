"""Endpoints del análisis de productos (InsightFlow.md §7.2, D34 y D35)."""

from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CompanyAccessDep, SessionDep
from app.api.indicators import check_points, or_422
from app.schemas.geography import SeriesPoint
from app.schemas.products import ProductEvolutionOut, ProductPage, ProductSummaryOut
from app.services import products
from app.services.indicators import Granularity
from app.services.products import ProductOrder

router = APIRouter(prefix="/companies/{company_id}/products", tags=["productos"])

# `country`: la `key` de un país de GET …/countries; sin él, todos los países.


@router.get("", response_model=ProductPage)
def list_products(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                  session: SessionDep, order: ProductOrder = ProductOrder.NET_SALES,
                  country: str | None = None,
                  limit: Annotated[int, Query(ge=1, le=500)] = 50, cursor: str | None = None):
    """Los productos de una moneda, de más a menos ventas netas o unidades.

    Por páginas: para la siguiente, se envía como `cursor` el `next_cursor` recibido."""
    page = or_422(lambda: products.ranking(
        session, access=access, currency=currency, date_from=date_from, date_to=date_to,
        order=order, country=country, limit=limit, after=cursor))
    return ProductPage(items=page.items, next_cursor=page.next_cursor)


@router.get("/summary", response_model=ProductSummaryOut)
def get_summary(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                country: str | None = None):
    """Por moneda: cuántos productos hay, cuánto suman y lo que queda fuera de la lista
    (descuentos y ventas sin código de producto)."""
    result = or_422(lambda: products.summary(session, access=access, date_from=date_from,
                                             date_to=date_to, country=country))
    return ProductSummaryOut(**asdict(result), definitions=products.DEFINITIONS)


@router.get("/evolution", response_model=ProductEvolutionOut)
def get_evolution(currency: str, product_ref: str, date_from: date, date_to: date,
                  access: CompanyAccessDep, session: SessionDep,
                  granularity: Granularity = Granularity.MONTH, country: str | None = None):
    """Ventas netas de un producto por día, semana o mes."""
    check_points(date_from, date_to, granularity)
    points = or_422(lambda: products.product_evolution(
        session, access=access, currency=currency, product_ref=product_ref,
        date_from=date_from, date_to=date_to, granularity=granularity, country=country))
    return ProductEvolutionOut(currency=currency, product_ref=product_ref, country=country,
                               granularity=granularity.value,
                               points=[SeriesPoint(period_start=s, net_sales=a) for s, a in points])
