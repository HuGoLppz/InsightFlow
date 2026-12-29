"""Endpoints del análisis de productos y categorías (InsightFlow.md §7.2, D34, D35, D54, D55 y D124)."""

from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.analysis import CompareDep, PlaceDep, SavedDep, check_points
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.geography import SeriesPoint
from app.schemas.baskets import TogetherOut
from app.schemas.products import (CategoriesOut, CategoryComparisonOut, ComparedCategoryOut,
                                  ComparedProductOut, ModelDetailOut, ModelsOut, ProductComparisonOut,
                                  ProductEvolutionOut, ProductPage, ProductSummaryOut)
from app.models import CodeKind
from app.services import baskets, categories, margins, merges, products, variants
from app.services.compare import with_other_sum
from app.services.indicators import Granularity
from app.services.pagination import Direction
from app.services.product_abc import AbcGroup
from app.services.products import MAX_COMPARED, ProductOrder

router = APIRouter(prefix="/companies/{company_id}/products", tags=["productos"])
categories_router = APIRouter(prefix="/companies/{company_id}/categories", tags=["categorías"])
models_router = APIRouter(prefix="/companies/{company_id}/models", tags=["modelos"])


@router.get("", response_model=ProductPage)
def list_products(currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
                  session: SessionDep, place: PlaceDep, saved: SavedDep,
                  order: ProductOrder = ProductOrder.NET_SALES,
                  limit: Annotated[int, Query(ge=1, le=500)] = 50, cursor: str | None = None,
                  direction: Direction | None = None, group: AbcGroup | None = None,
                  compare: CompareDep = None):
    """Los productos de una moneda, de más a menos ventas netas o unidades.

    Por páginas: para la siguiente, se envía como `cursor` el `next_cursor` recibido."""
    def build() -> ProductPage:
        page = products.ranking(
            session, access=access, currency=currency, date_from=date_from, date_to=date_to,
            order=order, place=place, limit=limit, after=cursor, direction=direction,
            group=group, compare=compare)
        return ProductPage(items=page.items, next_cursor=page.next_cursor)
    return saved.respond(build)


@router.get("/summary", response_model=ProductSummaryOut)
def get_summary(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                place: PlaceDep, saved: SavedDep, compare: CompareDep = None):
    """Por moneda: cuántos productos hay, cuánto suman y lo que queda fuera de la lista
    (descuentos y ventas sin código de producto)."""
    def build() -> ProductSummaryOut:
        result = products.summary(session, access=access, date_from=date_from, date_to=date_to,
                                  place=place, compare=compare)
        return ProductSummaryOut(**asdict(result), definitions=products.DEFINITIONS | margins.definitions(
            any(block.margin for block in result.by_currency)))
    return saved.respond(build)


@router.get("/evolution", response_model=ProductEvolutionOut)
def get_evolution(currency: str, product_ref: str, date_from: date, date_to: date,
                  access: CompanyAccessDep, session: SessionDep, place: PlaceDep, saved: SavedDep,
                  granularity: Granularity = Granularity.MONTH, compare: CompareDep = None):
    """Las cifras de un producto, su modelo, si lo tiene, y sus ventas netas por día, semana o mes."""
    check_points(date_from, date_to, granularity)

    def build() -> ProductEvolutionOut:
        main = merges.main_code(session, access, CodeKind.PRODUCT, product_ref)     # D118.
        (found,) = products.comparison(
            session, access=access, currency=currency, product_refs=[main],
            date_from=date_from, date_to=date_to, granularity=granularity, place=place)
        model = products.model_of(session, access=access, product_ref=main)
        other, change = with_other_sum(
            session, access, compare, date_from, date_to, found.net_sales,
            lambda start, end: products.net_sales_of(
                session, access=access, currency=currency, product_ref=main, date_from=start,
                date_to=end, place=place))
        return ProductEvolutionOut(
            currency=currency, product_ref=main, product_name=found.product_name,
            net_sales=found.net_sales, units=found.units, share_pct=found.share_pct,
            model_key=model and model[0], model=model and model[1], compared=change,
            comparison=other, country=place.country, region=place.region,
            granularity=granularity.value, points=_points(found.points))
    return saved.respond(build)


@router.get("/comparison", response_model=ProductComparisonOut)
def get_comparison(currency: str,
                   product_ref: Annotated[list[str], Query(min_length=1, max_length=MAX_COMPARED)],
                   date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                   place: PlaceDep, saved: SavedDep,
                   granularity: Granularity = Granularity.MONTH):
    """Hasta 5 productos en los mismos periodos: `product_ref` se repite, uno por producto."""
    check_points(date_from, date_to, granularity)

    def build() -> ProductComparisonOut:
        # Dos unidos entre sí son el mismo: sale una vez (D118).
        mains = [merges.main_code(session, access, CodeKind.PRODUCT, ref) for ref in product_ref]
        compared = products.comparison(
            session, access=access, currency=currency, product_refs=mains,
            date_from=date_from, date_to=date_to, granularity=granularity, place=place)
        return ProductComparisonOut(
            currency=currency, country=place.country, region=place.region,
            granularity=granularity.value,
            products=[ComparedProductOut(
                product_ref=p.product_ref, product_name=p.product_name, net_sales=p.net_sales,
                units=p.units, share_pct=p.share_pct, points=_points(p.points)) for p in compared],
            definitions=products.COMPARISON_DEFINITIONS)
    return saved.respond(build)


@categories_router.get("", response_model=CategoriesOut)
def list_categories(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                    place: PlaceDep, saved: SavedDep, compare: CompareDep = None):
    """Ventas netas, unidades y productos de cada categoría del periodo, por moneda, de más a
    menos ventas."""
    def build() -> CategoriesOut:
        result = categories.categories(session, access=access, date_from=date_from,
                                       date_to=date_to, place=place, compare=compare)
        return CategoriesOut(**asdict(result), definitions=categories.DEFINITIONS | margins.definitions(
            any(block.margin for block in result.by_currency)))
    return saved.respond(build)


@categories_router.get("/comparison", response_model=CategoryComparisonOut)
def get_category_comparison(
        currency: str,
        category: Annotated[list[str], Query(min_length=1, max_length=MAX_COMPARED)],
        date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
        place: PlaceDep, saved: SavedDep, granularity: Granularity = Granularity.MONTH):
    """La evolución de hasta 5 categorías: `category` (su `key` en la lista) se repite."""
    check_points(date_from, date_to, granularity)

    def build() -> CategoryComparisonOut:
        compared = categories.comparison(
            session, access=access, currency=currency, keys=category, date_from=date_from,
            date_to=date_to, granularity=granularity, place=place)
        return CategoryComparisonOut(
            currency=currency, country=place.country, region=place.region,
            granularity=granularity.value,
            categories=[ComparedCategoryOut(key=key, points=_points(points))
                        for key, points in compared.items()])
    return saved.respond(build)


def _points(series: list[tuple[date, Decimal]]) -> list[SeriesPoint]:
    return [SeriesPoint(period_start=start, net_sales=amount) for start, amount in series]


@models_router.get("", response_model=ModelsOut)
def list_models(date_from: date, date_to: date, access: CompanyAccessDep, session: SessionDep,
                place: PlaceDep, saved: SavedDep, compare: CompareDep = None):
    """Ventas netas, unidades y códigos de cada modelo del periodo, por moneda, de más a menos
    ventas."""
    def build() -> ModelsOut:
        result = variants.models(session, access=access, date_from=date_from, date_to=date_to,
                                 place=place, compare=compare)
        found = asdict(result)
        for block in found["by_currency"]:
            block["models"] = [row | {"model": row["category"]} for row in block.pop("categories")]
        return ModelsOut(**found, definitions=variants.DEFINITIONS | margins.definitions(
            any(block.margin for block in result.by_currency)))
    return saved.respond(build)


@models_router.get("/detail", response_model=ModelDetailOut)
def get_model(model: str, currency: str, date_from: date, date_to: date, access: CompanyAccessDep,
              session: SessionDep, place: PlaceDep, saved: SavedDep,
              granularity: Granularity = Granularity.MONTH, compare: CompareDep = None):
    """Un modelo (su `key` en la lista): su evolución, y sus tallas y colores con sus existencias."""
    check_points(date_from, date_to, granularity)

    def build() -> ModelDetailOut:
        found = variants.detail(session, access=access, currency=currency, key=model,
                                date_from=date_from, date_to=date_to, place=place,
                                granularity=granularity, compare=compare)
        return ModelDetailOut(**asdict(found) | {"points": _points(found.points)}, definitions=variants.VARIANT_DEFINITIONS
                              | margins.definitions(any(v.margin for v in found.variants)))
    return saved.respond(build)


@models_router.get("/together", response_model=TogetherOut)
def get_models_together(model: str, currency: str, date_from: date, date_to: date,
                        access: CompanyAccessDep, session: SessionDep, place: PlaceDep,
                        saved: SavedDep):
    """Los modelos que van en los mismos pedidos que uno (20 o más), por *lift*. Con la misma forma
    que los productos: la clave del modelo va en `product_ref`, y su nombre, en `product_name`."""
    def build() -> TogetherOut:
        result = baskets.models_together(session, access=access, currency=currency, key=model,
                                         date_from=date_from, date_to=date_to, place=place)
        return TogetherOut(**asdict(result), definitions=baskets.DEFINITIONS)
    return saved.respond(build)
