"""Devoluciones, anulaciones y descuentos (IMPROVEMENTS.md, mejora 11; D78).

- Devoluciones (`return`) y anulaciones (`cancellation`) van por separado, porque significan
  cosas distintas, y en positivo: es lo que se resta de las ventas. Cada una cuenta el día en
  que se hace y no se empareja con su venta (D3).
- La tasa es lo devuelto y anulado entre lo vendido en lo mismo que se mira. Con menos de 10
  ventas no se da: con una venta y una devolución, el 100 % no dice nada.
- Los descuentos en líneas propias (`discount`) restan de las ventas netas y no son de ningún
  producto (D34). Los que una venta ya lleva restados en el precio (`discount_amount`, D11) se
  dan aparte, solo de las ventas: ni se suman a los otros ni se restan dos veces.

Ventas − devoluciones − anulaciones − descuentos son las ventas netas del panel (D1).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import case, func, literal, or_, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, local_period_start, most_frequent_forms
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, Granularity, period_starts, week_start_of
from app.services.pagination import Direction, Page, sorted_page
from app.services.places import EVERYWHERE, Place, group_key, text_key
from app.services.products import PRODUCT_TYPES, ranked_names

MIN_SALES = 10

DEFINITIONS = texts({
    "sales": "Importe de las ventas del periodo, antes de restar devoluciones, anulaciones y "
             "descuentos. Restándolos salen las ventas netas del panel (D1).",
    "returned": "Importe de las devoluciones y, aparte, de las anulaciones. Cada una cuenta el día "
                "en que se hace, no el de su venta (D3).",
    "rate": "(Devoluciones + anulaciones) / ventas × 100. Como no se emparejan con su venta, puede "
            "pasar del 100 % si lo vendido es de antes. Con menos de {min_sales} ventas no se da: "
            "no diría nada (D78).",
    "discounts": "Descuentos que vienen en su propia línea, como un vale. No son de ningún "
                 "producto.",
    "price_discounts": "Descuentos que las ventas ya llevan restados en el precio, si el archivo de "
                       "origen los trae. Son aparte: las ventas ya los tienen quitados. Van como "
                       "vienen en el archivo, con impuestos si sus precios los incluyen, y no "
                       "cuentan los de líneas devueltas o anuladas.",
}, min_sales=MIN_SALES)



class ReturnOrder(StrEnum):
    AMOUNT = "amount"                       # Devuelto más anulado.
    RATE = "rate"
    PRICE_DISCOUNTS = "price_discounts"
    NAME = "name"
    SALES = "sales"
    RETURNED = "returned"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True, kw_only=True)
class Figures:
    """Lo común a una moneda, un periodo, un producto o una categoría."""
    sales: Decimal
    returned: Decimal
    cancelled: Decimal
    sale_lines: int
    rate_pct: Decimal | None            # None con menos de MIN_SALES ventas.
    price_discounts: Decimal | None     # None si ninguna venta trae ese dato.


@dataclass(frozen=True, slots=True, kw_only=True)
class CurrencyReturns(Figures):
    currency: str
    discounts: Decimal
    net_sales: Decimal
    undone_without_product: Decimal     # Devuelto y anulado sin código: no está en la lista.


@dataclass(frozen=True, slots=True, kw_only=True)
class ReturnsPoint(Figures):
    period_start: date
    discounts: Decimal


@dataclass(frozen=True, slots=True, kw_only=True)
class ProductReturns(Figures):
    product_ref: str
    product_name: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class CategoryReturns(Figures):
    key: str
    category: str | None                # La forma más frecuente del texto (D55).


@dataclass(frozen=True, slots=True)
class ReturnsSummary:
    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyReturns]


def _sum(*types: LineType):
    return func.coalesce(func.sum(SalesLine.amount).filter(SalesLine.line_type.in_(types)),
                         literal(Decimal("0")))


_SALE_LINES = func.count().filter(SalesLine.line_type == LineType.SALE)
_UNDONE = -_sum(LineType.RETURN, LineType.CANCELLATION)
# Sin redondear, para ordenar; se enseña con un decimal.
_RATE = case(((_SALE_LINES >= MIN_SALES) & (_sum(LineType.SALE) > 0),
              _UNDONE * 100 / _sum(LineType.SALE)))
_PRICE_DISCOUNTS = func.sum(SalesLine.discount_amount).filter(SalesLine.line_type == LineType.SALE)
_DISCOUNTS = -_sum(LineType.DISCOUNT)
_FIGURES = (_sum(LineType.SALE).label("sales"), (-_sum(LineType.RETURN)).label("returned"),
            (-_sum(LineType.CANCELLATION)).label("cancelled"), _SALE_LINES.label("sale_lines"),
            func.round(_RATE, 1).label("rate_pct"), _PRICE_DISCOUNTS.label("price_discounts"))


def summary(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
            place: Place = EVERYWHERE) -> ReturnsSummary:
    """Por moneda: de las ventas a las ventas netas, y la tasa."""
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    without_product = -func.coalesce(func.sum(SalesLine.amount).filter(
        SalesLine.line_type.in_((LineType.RETURN, LineType.CANCELLATION)),
        SalesLine.product_ref.is_(None)), literal(Decimal("0")))
    rows = session.execute(
        lines.where(SalesLine.line_type.in_(NET_SALES_TYPES))
        .with_only_columns(SalesLine.currency, *_FIGURES, _DISCOUNTS.label("discounts"),
                           _sum(*NET_SALES_TYPES).label("net_sales"),
                           without_product.label("undone_without_product"))
        .group_by(SalesLine.currency).order_by(SalesLine.currency)).mappings()
    return ReturnsSummary(tz.key, date_from, date_to, [CurrencyReturns(**row) for row in rows])


def evolution(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
              date_to: date, granularity: Granularity,
              place: Place = EVERYWHERE) -> list[ReturnsPoint]:
    """Lo mismo por día, semana o mes; los periodos sin nada, con 0."""
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    start = local_period_start(granularity, tz, week_start_of(session, access))
    rows = session.execute(
        lines.where(SalesLine.currency == currency, SalesLine.line_type.in_(NET_SALES_TYPES))
        .with_only_columns(start.label("period_start"), *_FIGURES, _DISCOUNTS.label("discounts"))
        .group_by(start)).mappings()
    points = {row["period_start"]: ReturnsPoint(**row) for row in rows}
    zero = Decimal("0")
    return [points.get(day) or ReturnsPoint(
        period_start=day, sales=zero, returned=zero, cancelled=zero, discounts=zero, sale_lines=0,
        rate_pct=None, price_discounts=None)
        for day in period_starts(date_from, date_to, granularity,
                         week_start_of(session, access))]


def products(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
             date_to: date, order: ReturnOrder = ReturnOrder.AMOUNT, place: Place = EVERYWHERE,
             limit: int = 50, after: str | None = None,
             direction: Direction | None = None) -> Page[ProductReturns]:
    """Los productos con algo devuelto, anulado o descontado en el precio.

    Sin `direction`, las cifras van de más a menos y el nombre, de la A a la Z. Los empates van
    por código y lo que no tiene dato, al final (T55). `after` es el `next_cursor` de la página anterior."""
    _, lines = lines_in_period(session, access, date_from, date_to, place)
    lines = lines.where(SalesLine.currency == currency, SalesLine.line_type.in_(PRODUCT_TYPES),
                        SalesLine.product_ref.is_not(None))
    totals = (lines.with_only_columns(SalesLine.product_ref.label("product_ref"), *_FIGURES,
                                      _RATE.label("exact_rate"))
              .group_by(SalesLine.product_ref)
              .having(or_(_UNDONE != 0, _PRICE_DISCOUNTS > 0)).subquery("totals"))
    names = ranked_names(lines)
    ref = totals.c.product_ref
    query = (select(totals, names.c.name.label("product_name"))
             .outerjoin(names, (names.c.ref == ref) & (names.c.position == 1)))
    # Las mismas cuentas de cada fila, sobre sus totales ya sumados.
    undone = totals.c.returned + totals.c.cancelled
    value, type_ = {
        ReturnOrder.AMOUNT: (undone, "number"),
        ReturnOrder.RATE: (totals.c.exact_rate, "number"),
        ReturnOrder.PRICE_DISCOUNTS: (totals.c.price_discounts, "number"),
        ReturnOrder.SALES: (totals.c.sales, "number"),
        ReturnOrder.RETURNED: (totals.c.returned, "number"),
        ReturnOrder.CANCELLED: (totals.c.cancelled, "number"),
        ReturnOrder.NAME: (func.lower(names.c.name), "text"),
    }[order]
    if direction is None:
        direction = Direction.ASC if order is ReturnOrder.NAME else Direction.DESC
    rows, next_cursor = sorted_page(
        session, query, value=value, key=ref, type_=type_, direction=direction, limit=limit,
        after=after, kind=repr(("returns", currency, order.value, place)))
    skip = ("exact_rate", "sort_value", "sort_key")
    return Page(items=[ProductReturns(**{name: value for name, value in row._mapping.items()
                                         if name not in skip}) for row in rows],
                next_cursor=next_cursor)


def categories(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
               date_to: date, place: Place = EVERYWHERE) -> list[CategoryReturns]:
    """Todas las categorías con alguna línea (D55), de más a menos devuelto y anulado."""
    _, lines = lines_in_period(session, access, date_from, date_to, place)
    lines = lines.where(SalesLine.currency == currency, SalesLine.line_type.in_(PRODUCT_TYPES))
    category = text_key(SalesLine.product_category)
    rows = session.execute(lines.with_only_columns(category.label("text"), *_FIGURES)
                           .group_by(category)).mappings().all()
    forms = most_frequent_forms(session.execute(
        lines.where(SalesLine.product_category.is_not(None))
        .with_only_columns(category, SalesLine.product_category, func.count(),
                           func.max(SalesLine.transaction_date))
        .group_by(category, SalesLine.product_category)).all())
    items = [CategoryReturns(key=group_key(row["text"]), category=forms.get(row["text"]),
                             **{name: value for name, value in row.items() if name != "text"})
             for row in rows]
    return sorted(items, key=lambda c: (-(c.returned + c.cancelled), c.category is None, c.key))
