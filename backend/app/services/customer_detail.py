"""La ficha de un cliente: sus cifras, su evolución, sus documentos y sus productos (D73).

Sigue las reglas de los demás análisis, para que las cifras cuadren con ellos:

- ventas netas de D1, y pedidos, unidades e importe medio como en el panel (D24);
- última compra y días sin comprar como en el RFM (D28), hasta el final del periodo;
- los productos, como en «Productos» (D34 y D35): sin los descuentos.

Recorre las líneas del cliente sin un índice propio: con medio millón de líneas tarda
unos 50 ms.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, Select, case, cast, func, or_, select
from sqlalchemy.orm import Session

from app.models import SalesLine
from app.services import indicators
from app.services.access import CompanyAccess
from app.services.analysis import filled_series, lines_in_period, local_period_start
from app.services.errors import NotFound
from app.services.imports.canonical import LineType
from app.services.indicators import (NET_SALES_TYPES, UNIT_TYPES, CurrencyIndicators, Granularity)
from app.services.pagination import InvalidCursor, Page, decode_cursor, encode_cursor
from app.services.places import EVERYWHERE, Place
from app.services.sales import counted_sales_lines

DEFINITIONS = {
    **{name: indicators.DEFINITIONS[name]
       for name in ("net_sales", "orders", "units", "average_order_value")},
    "last_purchase": "Día de la última venta del periodo. Las anulaciones y devoluciones no "
                     "son compras. Los días sin comprar se cuentan hasta el final del periodo.",
    "documents": "Todos los documentos del cliente con ventas, anulaciones, devoluciones o "
                 "descuentos. Solo son pedidos los que tienen alguna venta.",
    "products": "Ventas + anulaciones + devoluciones de cada producto. Sin descuentos, que no "
                "son de ningún producto (D34).",
}


@dataclass(frozen=True, slots=True)
class CustomerDetail:
    currencies: list[str]           # Las de toda su historia, aunque no estén en el periodo.
    indicators: CurrencyIndicators
    first_purchase: date | None
    last_purchase: date | None
    recency_days: int | None
    points: list[tuple[date, Decimal]]


@dataclass(frozen=True, slots=True)
class CustomerDocument:
    document_id: str | None         # None: las líneas sin documento, juntas y al final.
    day: date | None                # Su primer día en el periodo.
    is_order: bool
    lines: int
    units: Decimal | None           # Sin dato si a alguna línea le falta la cantidad (D24).
    net_sales: Decimal


def detail(session: Session, *, access: CompanyAccess, customer: str, currency: str,
           date_from: date, date_to: date, granularity: Granularity,
           place: Place = EVERYWHERE) -> CustomerDetail:
    """Las cifras de un cliente en una moneda y un periodo. NotFound si no tiene ventas."""
    tz, lines = _lines(session, access, customer, currency, date_from, date_to, place)
    currencies = list(session.scalars(
        counted_sales_lines(access)
        .where(SalesLine.customer_ref == customer, SalesLine.line_type.in_(NET_SALES_TYPES))
        .with_only_columns(SalesLine.currency).distinct().order_by(SalesLine.currency)))
    if not currencies:
        raise NotFound("este cliente no tiene ventas confirmadas en la empresa")

    day = cast(func.timezone(tz.key, SalesLine.transaction_date), Date)
    first, last = session.execute(
        lines.where(SalesLine.line_type == LineType.SALE)
        .with_only_columns(func.min(day), func.max(day))).one()
    start = local_period_start(granularity, tz)
    points = session.execute(lines.with_only_columns(start, func.sum(SalesLine.amount))
                             .group_by(start)).all()
    return CustomerDetail(
        currencies=currencies,
        indicators=next(iter(indicators.of_lines(session, lines)),
                        indicators.without_sales(currency)),
        first_purchase=first, last_purchase=last,
        recency_days=(date_to - last).days if last else None,
        points=filled_series(points, date_from, date_to, granularity))


def documents(session: Session, *, access: CompanyAccess, customer: str, currency: str,
              date_from: date, date_to: date, place: Place = EVERYWHERE, limit: int = 20,
              after: str | None = None) -> Page[CustomerDocument]:
    """Los documentos de un cliente, del más reciente al más antiguo y por páginas."""
    tz, lines = _lines(session, access, customer, currency, date_from, date_to, place)
    is_unit = SalesLine.line_type.in_(UNIT_TYPES)
    without_quantity = func.count().filter(is_unit, SalesLine.quantity.is_(None))
    docs = (lines.with_only_columns(
        SalesLine.document_id.label("id"),
        func.min(SalesLine.transaction_date).label("moment"),
        cast(func.timezone(tz.key, func.min(SalesLine.transaction_date)), Date).label("day"),
        (func.count().filter(SalesLine.line_type == LineType.SALE) > 0).label("is_order"),
        func.count().label("lines"),
        case((without_quantity > 0, None),
             else_=func.coalesce(func.sum(SalesLine.quantity).filter(is_unit), 0)).label("units"),
        func.sum(SalesLine.amount).label("net"))
        .group_by(SalesLine.document_id).subquery("docs"))
    query = (select(docs).order_by(docs.c.id.is_(None), docs.c.moment.desc(), docs.c.id)
             .limit(limit + 1))
    kind = repr(("customer-documents", customer, currency, date_from, date_to, place))
    if after is not None:
        moment, last_id = _cursor(after, kind)
        query = query.where(or_(docs.c.id.is_(None), docs.c.moment < moment,
                                (docs.c.moment == moment) & (docs.c.id > last_id)))
    rows = session.execute(query).all()
    more, rows = len(rows) > limit, rows[:limit]
    items = [CustomerDocument(row.id, row.day if row.id is not None else None, row.is_order,
                              row.lines, row.units, row.net) for row in rows]
    # Las líneas sin documento son una sola fila, la última: nunca hay página después.
    return Page(items=items, next_cursor=encode_cursor(
        kind, [rows[-1].moment.isoformat(), rows[-1].id]) if more else None)


def _lines(session: Session, access: CompanyAccess, customer: str, currency: str,
           date_from: date, date_to: date, place: Place) -> tuple:
    """Las líneas de ventas netas (D1) del cliente en una moneda y un periodo."""
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    query: Select = lines.where(SalesLine.customer_ref == customer, SalesLine.currency == currency,
                                SalesLine.line_type.in_(NET_SALES_TYPES))
    return tz, query


def _cursor(cursor: str, kind: str) -> tuple[datetime, str]:
    values = decode_cursor(cursor, kind)
    if len(values) != 2 or not all(isinstance(v, str) for v in values):
        raise InvalidCursor()
    try:
        moment = datetime.fromisoformat(values[0])
    except ValueError:
        raise InvalidCursor() from None
    if moment.tzinfo is None:
        raise InvalidCursor()
    return moment, values[1]
