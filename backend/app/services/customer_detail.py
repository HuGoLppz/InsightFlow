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
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Date, Integer, Select, case, cast, func, select
from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.models import CodeKind, SalesLine
from app.services import indicators, merges
from app.services.access import CompanyAccess
from app.services.analysis import filled_series, lines_in_period, local_period_start
from app.services.errors import NotFound
from app.services.imports.canonical import LineType
from app.services.indicators import (NET_SALES_TYPES, UNIT_TYPES, CurrencyIndicators, Granularity)
from app.services.indicators import week_start_of
from app.services.pagination import Direction, Page, sorted_page
from app.services.places import EVERYWHERE, Place
from app.services.sales import counted_sales_lines

DEFINITIONS = texts({
    **{name: indicators.DEFINITIONS[name]
       for name in ("net_sales", "orders", "units", "average_order_value")},
    "last_purchase": "Día de la última venta del periodo. Las anulaciones y devoluciones no "
                     "son compras. Los días sin comprar se cuentan hasta el final del periodo.",
    "documents": "Todos los documentos del cliente con ventas, anulaciones, devoluciones o "
                 "descuentos. Solo son pedidos los que tienen alguna venta.",
    "products": "Ventas + anulaciones + devoluciones de cada producto. Sin descuentos, que no "
                "son de ningún producto (D34).",
})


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
        .where(merges.is_one_of(session, access, CodeKind.CUSTOMER, [customer]),
               SalesLine.line_type.in_(NET_SALES_TYPES))
        .with_only_columns(SalesLine.currency).distinct().order_by(SalesLine.currency)))
    if not currencies:
        raise NotFound(_("este cliente no tiene ventas confirmadas en la empresa"))

    day = cast(func.timezone(tz.key, SalesLine.transaction_date), Date)
    first, last = session.execute(
        lines.where(SalesLine.line_type == LineType.SALE)
        .with_only_columns(func.min(day), func.max(day))).one()
    start = local_period_start(granularity, tz, week_start_of(session, access))
    points = session.execute(lines.with_only_columns(start, func.sum(SalesLine.amount))
                             .group_by(start)).all()
    return CustomerDetail(
        currencies=currencies,
        indicators=next(iter(indicators.of_lines(session, lines)),
                        indicators.without_sales(currency)),
        first_purchase=first, last_purchase=last,
        recency_days=(date_to - last).days if last else None,
        points=filled_series(points, date_from, date_to, granularity,
                         week_start_of(session, access)))


class DocumentOrder(StrEnum):
    DOCUMENT = "document"
    DATE = "date"
    KIND = "kind"               # Con `desc`, primero los pedidos.
    LINES = "lines"
    UNITS = "units"
    NET_SALES = "net_sales"


def documents(session: Session, *, access: CompanyAccess, customer: str, currency: str,
              date_from: date, date_to: date, place: Place = EVERYWHERE, limit: int = 20,
              after: str | None = None, order: DocumentOrder = DocumentOrder.DATE,
              direction: Direction | None = None) -> Page[CustomerDocument]:
    """Los documentos de un cliente, por páginas: sin elegir, del más reciente al más antiguo.
    Las líneas sin documento son una fila, sin número, fecha ni tipo: va al final (T55)."""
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
    no_document = docs.c.id.is_(None)
    value, type_ = {
        DocumentOrder.DOCUMENT: (func.lower(docs.c.id), "text"),
        DocumentOrder.DATE: (case((no_document, None), else_=docs.c.moment), "datetime"),
        DocumentOrder.KIND: (case((no_document, None), else_=cast(docs.c.is_order, Integer)),
                             "number"),
        DocumentOrder.LINES: (docs.c.lines, "number"),
        DocumentOrder.UNITS: (docs.c.units, "number"),
        DocumentOrder.NET_SALES: (docs.c.net, "number"),
    }[order]
    if direction is None:
        direction = Direction.ASC if order is DocumentOrder.DOCUMENT else Direction.DESC
    rows, next_cursor = sorted_page(
        session, select(docs), value=value, key=func.coalesce(docs.c.id, ""), type_=type_,
        direction=direction, limit=limit, after=after,
        kind=repr(("customer-documents", customer, currency, date_from, date_to, place,
                   order.value)))
    items = [CustomerDocument(row.id, row.day if row.id is not None else None, row.is_order,
                              row.lines, row.units, row.net) for row in rows]
    return Page(items=items, next_cursor=next_cursor)


def _lines(session: Session, access: CompanyAccess, customer: str, currency: str,
           date_from: date, date_to: date, place: Place) -> tuple:
    """Las líneas de ventas netas (D1) del cliente en una moneda y un periodo."""
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    query: Select = lines.where(merges.is_one_of(session, access, CodeKind.CUSTOMER, [customer]),
                                SalesLine.currency == currency,
                                SalesLine.line_type.in_(NET_SALES_TYPES))
    return tz, query
