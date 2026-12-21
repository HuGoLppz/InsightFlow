"""Endpoints del análisis de productos y categorías (InsightFlow.md §7.2, D34, D35, D54 y D55)."""

from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CompanyAccessDep, SessionDep
from app.api.indicators import check_points, or_422
from app.schemas.geography import SeriesPoint
from app.schemas.products import (CategoriesOut, CategoryComparisonOut, ComparedCategoryOut,
                                  ComparedProductOut, ProductComparisonOut, ProductEvolutionOut,
                                  ProductPage, ProductSummaryOut)
from app.services import categories, products
from app.services.indicators import Granularity
from app.services.products import MAX_COMPARED, ProductOrder

router = APIRouter(prefix="/companies/{company_id}/products", tags=["productos"])
categories_router = APIRouter(prefix="/companies/{company_id}/categories", tags=["categorías"])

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


@router.get("/comparison", response_model=ProductComparisonOut)
def get_comparison(currency: str,
                   product_ref: Annotated[list[str], Query(min_length=1, max_length=MAX_COMPARED)],
                   date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                   granularity: Granularity = Granularity.MONTH, country: str | None = None):
    """Hasta 5 productos en los mismos periodos: `product_ref` se repite, uno por producto."""
    check_points(date_from, date_to, granularity)
    compared = or_422(lambda: products.comparison(
        session, access=access, currency=currency, product_refs=product_ref,
        date_from=date_from, date_to=date_to, granularity=granularity, country=country))
    return ProductComparisonOut(
        currency=currency, country=country, granularity=granularity.value,
        products=[ComparedProductOut(
            product_ref=p.product_ref, product_name=p.product_name, net_sales=p.net_sales,
            units=p.units, share_pct=p.share_pct, points=_points(p.points)) for p in compared],
        definitions=products.COMPARISON_DEFINITIONS)


@categories_router.get("", response_model=CategoriesOut)
def list_categories(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                    country: str | None = None):
    """Ventas netas, unidades y productos de cada categoría del periodo, por moneda, de más a
    menos ventas."""
    result = or_422(lambda: categories.categories(session, access=access, date_from=date_from,
                                                  date_to=date_to, country=country))
    return CategoriesOut(**asdict(result), definitions=categories.DEFINITIONS)


@categories_router.get("/comparison", response_model=CategoryComparisonOut)
def get_category_comparison(
        currency: str,
        category: Annotated[list[str], Query(min_length=1, max_length=MAX_COMPARED)],
        date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
        granularity: Granularity = Granularity.MONTH, country: str | None = None):
    """La evolución de hasta 5 categorías: `category` (su `key` en la lista) se repite."""
    check_points(date_from, date_to, granularity)
    compared = or_422(lambda: categories.comparison(
        session, access=access, currency=currency, keys=category, date_from=date_from,
        date_to=date_to, granularity=granularity, country=country))
    return CategoryComparisonOut(
        currency=currency, country=country, granularity=granularity.value,
        categories=[ComparedCategoryOut(key=key, points=_points(points))
                    for key, points in compared.items()])


def _points(series: list[tuple[date, Decimal]]) -> list[SeriesPoint]:
    return [SeriesPoint(period_start=start, net_sales=amount) for start, amount in series]
