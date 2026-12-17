"""Análisis de productos (InsightFlow.md §7.2, D34 y D35).

- Ventas netas de un producto: ventas + anulaciones + devoluciones de su código.
  Los descuentos no son de ningún producto: se dan aparte, como lo que falta para
  llegar a las ventas netas del panel (D1).
- Unidades: las de D24; sin dato si alguna de esas líneas no tiene cantidad.
- Nombre: la descripción más frecuente en lo consultado; si empatan, la más
  reciente y después la primera por orden alfabético (D35).
- Siempre por moneda (D24), con las cargas confirmadas del periodo en la zona de
  la empresa, y, si se pide, solo de un país (su clave de geography).

Como el RFM, recorre las líneas del periodo; no hay totales precalculados por
producto.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Numeric, case, cast, func, literal, or_, select
from sqlalchemy.orm import Session

from app.models import SalesLine
from app.services.access import CompanyAccess
from app.services.analysis import filled_series, lines_in_period, local_period_start
from app.services.geography import country_filter
from app.services.imports.canonical import LineType
from app.services.indicators import UNIT_TYPES, Granularity
from app.services.pagination import InvalidCursor, Page, decode_cursor, encode_cursor

# D34: lo que cuenta en las ventas netas de un producto. Son los tipos de las unidades.
PRODUCT_TYPES = UNIT_TYPES

# Los productos sin unidades van al final al ordenar por unidades.
_NO_UNITS = Decimal("-1e18")

DEFINITIONS = {
    "net_sales": "Ventas + anulaciones + devoluciones del producto. Sin descuentos, que no son "
                 "de ningún producto (D34): por eso la suma de los productos no es la del panel.",
    "units": "Unidades vendidas menos las anuladas y las devueltas. Sin dato si alguna de esas "
             "líneas no tiene cantidad.",
    "name": "La descripción más frecuente del producto en lo consultado; si empatan, la más "
            "reciente (D35).",
    "discounts": "Descuentos del periodo: cuentan en las ventas netas del panel, pero no en las "
                 "de ningún producto.",
    "without_product": "Ventas, anulaciones o devoluciones sin código de producto: tampoco "
                       "están en la lista.",
}


class ProductOrder(StrEnum):
    NET_SALES = "net_sales"
    UNITS = "units"


@dataclass(frozen=True, slots=True)
class ProductSales:
    product_ref: str
    product_name: str | None
    names: int                      # Descripciones distintas en lo consultado.
    net_sales: Decimal
    units: Decimal | None


@dataclass(frozen=True, slots=True)
class CurrencyProducts:
    currency: str
    products: int
    net_sales: Decimal              # Suma de los productos.
    discounts: Decimal
    lines_without_product: int
    net_sales_without_product: Decimal


@dataclass(frozen=True, slots=True)
class ProductSummary:
    timezone: str
    date_from: date
    date_to: date
    country: str | None
    by_currency: list[CurrencyProducts]


def summary(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
            country: str | None = None) -> ProductSummary:
    """Por moneda: cuántos productos hay, cuánto suman y lo que queda fuera de la lista."""
    tz, lines = _lines(session, access, date_from, date_to, country)
    is_product_line = SalesLine.line_type.in_(PRODUCT_TYPES)
    has_ref = SalesLine.product_ref.is_not(None)
    zero = literal(Decimal("0"))
    rows = session.execute(
        lines.where(SalesLine.line_type.in_((*PRODUCT_TYPES, LineType.DISCOUNT)))
        .with_only_columns(
            SalesLine.currency,
            func.count(SalesLine.product_ref.distinct()).filter(is_product_line),
            func.coalesce(func.sum(SalesLine.amount).filter(is_product_line, has_ref), zero),
            func.coalesce(func.sum(SalesLine.amount)
                          .filter(SalesLine.line_type == LineType.DISCOUNT), zero),
            func.count().filter(is_product_line, ~has_ref),
            func.coalesce(func.sum(SalesLine.amount).filter(is_product_line, ~has_ref), zero))
        .group_by(SalesLine.currency).order_by(SalesLine.currency)).all()
    return ProductSummary(tz.key, date_from, date_to, country,
                          [CurrencyProducts(*row) for row in rows])


def ranking(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
            date_to: date, order: ProductOrder = ProductOrder.NET_SALES,
            country: str | None = None, limit: int = 50,
            after: str | None = None) -> Page[ProductSales]:
    """Los productos de una moneda, de más a menos ventas netas o unidades, por páginas.

    Los empates se ordenan por código. `after` es el `next_cursor` de la página anterior.
    """
    _, lines = _lines(session, access, date_from, date_to, country)
    lines = lines.where(SalesLine.currency == currency, SalesLine.line_type.in_(PRODUCT_TYPES),
                        SalesLine.product_ref.is_not(None))
    without_quantity = func.count().filter(SalesLine.quantity.is_(None))
    totals = (lines.with_only_columns(
        SalesLine.product_ref.label("ref"),
        func.sum(SalesLine.amount).label("net"),
        case((without_quantity > 0, None), else_=func.sum(SalesLine.quantity)).label("units"))
        .group_by(SalesLine.product_ref).subquery("totals"))
    names = (lines.where(SalesLine.product_name.is_not(None)).with_only_columns(
        SalesLine.product_ref.label("ref"), SalesLine.product_name.label("name"),
        func.count().label("n"), func.max(SalesLine.transaction_date).label("last"))
        .group_by(SalesLine.product_ref, SalesLine.product_name).subquery("names"))
    ranked = select(
        names.c.ref, names.c.name,
        func.row_number().over(partition_by=names.c.ref,
                               order_by=(names.c.n.desc(), names.c.last.desc(),
                                         names.c.name.asc())).label("position"),
        func.count().over(partition_by=names.c.ref).label("names")).subquery("ranked")

    sort = (totals.c.net if order is ProductOrder.NET_SALES
            else func.coalesce(totals.c.units, cast(literal(_NO_UNITS), Numeric)))
    query = (select(totals.c.ref, totals.c.net, totals.c.units, ranked.c.name,
                    func.coalesce(ranked.c.names, 0).label("names"), sort.label("sort"))
             .outerjoin(ranked, (ranked.c.ref == totals.c.ref) & (ranked.c.position == 1))
             .order_by(sort.desc(), totals.c.ref.asc())
             .limit(limit + 1))
    kind = f"products:{currency}:{order.value}:{country or ''}"
    if after is not None:
        values = decode_cursor(after, kind)
        if len(values) != 2 or not all(isinstance(v, str) for v in values):
            raise InvalidCursor()
        try:
            last_sort = Decimal(values[0])
        except ArithmeticError:
            raise InvalidCursor() from None
        query = query.where(or_(sort < last_sort, (sort == last_sort) & (totals.c.ref > values[1])))
    rows = session.execute(query).all()
    more = len(rows) > limit
    rows = rows[:limit]
    items = [ProductSales(row.ref, row.name, row.names, row.net, row.units) for row in rows]
    return Page(items=items, next_cursor=encode_cursor(
        kind, [str(rows[-1].sort), rows[-1].ref]) if more else None)


def product_evolution(session: Session, *, access: CompanyAccess, currency: str,
                      product_ref: str, date_from: date, date_to: date,
                      granularity: Granularity,
                      country: str | None = None) -> list[tuple[date, Decimal]]:
    """Ventas netas de un producto por día, semana o mes; los periodos sin ventas, con 0."""
    tz, lines = _lines(session, access, date_from, date_to, country)
    start = local_period_start(granularity, tz)
    rows = session.execute(
        lines.where(SalesLine.currency == currency, SalesLine.product_ref == product_ref,
                    SalesLine.line_type.in_(PRODUCT_TYPES))
        .with_only_columns(start, func.sum(SalesLine.amount))
        .group_by(start)).all()
    return filled_series(rows, date_from, date_to, granularity)


def _lines(session: Session, access: CompanyAccess, date_from: date, date_to: date,
           country: str | None):
    condition = None if country is None else country_filter(country)
    tz, lines = lines_in_period(session, access, date_from, date_to)
    return tz, lines if condition is None else lines.where(condition)
