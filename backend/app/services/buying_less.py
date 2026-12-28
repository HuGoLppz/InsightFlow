"""Qué deja de comprar cada cliente que sigue comprando (D121).

- «Compran menos»: sus ventas netas de los últimos 3 meses son al menos un 30 % menores que las de
  los mismos 3 meses del año anterior. Comparar con el año anterior quita el efecto de la temporada.
- «Productos que han dejado de pedir»: la regla de los clientes que se pierden (D76), en cada
  cliente y producto, si después ha vuelto a comprar otra cosa.

Quien se está perdiendo del todo está en su lista (`lapsing.customers`) y no se repite aquí. Los
días se cuentan hasta el último con ventas de la empresa.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Date, Select, cast, func, literal, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import CodeKind, SalesLine
from app.services import indicators, lapsing, merges
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, months_before, more_work_memory
from app.services.compare import percent
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, UNIT_TYPES, Comparison
from app.services.pagination import Direction, sorted_page
from app.services.places import EVERYWHERE, Place
from app.services.products import ranked_names

MONTHS = 3
MIN_DROP_PCT = 30

DECLINING_DEFINITIONS = texts({
    "declining": "Clientes con alguna compra en los últimos {months} meses y unas ventas netas al "
                 "menos un {drop} % menores que en los mismos {months} meses del año anterior. Los que "
                 "llevan demasiado sin comprar nada están en «Clientes que se están perdiendo».",
    "period": "Los {months} meses acaban el último día con ventas de la empresa.",
    "change": "Ventas netas de estos {months} meses menos las de los mismos del año anterior.",
}, months=MONTHS, drop=MIN_DROP_PCT)

DROPPED_DEFINITIONS = texts({
    "dropped": "Productos que un cliente compró en {purchase_days} días distintos o más y lleva sin "
               "comprar más del doble de su intervalo habitual, al menos {days_without} días y menos "
               "de 12 meses, aunque después ha comprado otras cosas. Los clientes que llevan demasiado "
               "sin comprar nada están en «Clientes que se están perdiendo».",
    "usual_interval": "La mediana de los días entre las compras de ese producto por ese cliente. "
                      "Varios pedidos del mismo día cuentan como una sola compra.",
    "days_without": "Días desde que lo compró por última vez hasta el último día con ventas de la "
                    "empresa. Las anulaciones y devoluciones no son compras.",
    "net_sales": "Las ventas netas de ese producto a ese cliente en los 12 meses que terminan el día "
                 "de su última compra. Sin descuentos, que no son de ningún producto.",
    "reason": "No se sabe por qué lo dejó: puede que se agotara o que ya no se venda.",
}, purchase_days=lapsing.MIN_PURCHASE_DAYS, days_without=lapsing.MIN_DAYS_WITHOUT)


class DecliningOrder(StrEnum):
    CHANGE = "change"
    CHANGE_PCT = "change_pct"
    CUSTOMER = "customer"
    NET_SALES = "net_sales"
    PREVIOUS = "previous"
    LAST_PURCHASE = "last_purchase"


@dataclass(frozen=True, slots=True)
class DecliningCustomer:
    customer_ref: str
    net_sales: Decimal
    previous: Decimal
    change: Decimal
    change_pct: Decimal
    last_purchase: date


@dataclass(frozen=True, slots=True)
class DecliningPage:
    date_from: date | None              # Los últimos 3 meses; vacías si no hay ventas.
    date_to: date | None
    previous_from: date | None          # Los del año anterior; vacías si no hay datos de entonces.
    previous_to: date | None
    unavailable_reason: str | None
    total: int
    items: list[DecliningCustomer]
    next_cursor: str | None


class DroppedOrder(StrEnum):
    NET_SALES = "net_sales"
    CUSTOMER = "customer"
    NAME = "name"
    USUAL_INTERVAL = "usual_interval"
    PURCHASE_DAYS = "purchase_days"
    LAST_PURCHASE = "last_purchase"
    DAYS_WITHOUT = "days_without"


@dataclass(frozen=True, slots=True)
class DroppedProduct:
    customer_ref: str
    product_ref: str
    product_name: str | None
    purchase_days: int
    usual_interval_days: Decimal
    last_purchase: date
    days_without: int
    net_sales: Decimal


@dataclass(frozen=True, slots=True)
class DroppedPage:
    last_day: date | None
    total: int
    items: list[DroppedProduct]
    next_cursor: str | None


def declining(session: Session, *, access: CompanyAccess, currency: str,
              place: Place = EVERYWHERE, limit: int = 20, after: str | None = None,
              order: DecliningOrder = DecliningOrder.CHANGE,
              direction: Direction | None = None) -> DecliningPage:
    """Los clientes que compran menos que hace un año, por páginas: sin elegir, primero quien más
    dinero ha dejado de gastar."""
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    if covered.last_day is None:
        return DecliningPage(None, None, None, None, None, 0, [], None)
    end = covered.last_day
    start = months_before(end, MONTHS) + timedelta(days=1)
    other = indicators.other_period(session, access=access, date_from=start, date_to=end,
                                    compare=Comparison.YEAR)
    if other.date_from is None:
        return DecliningPage(start, end, None, None, other.unavailable_reason, 0, [], None)
    more_work_memory(session)
    tz, history = _of_customers(session, access, currency, covered, place)
    _, now = lines_in_period(session, access, start, end, place)
    _, before = lines_in_period(session, access, other.date_from, other.date_to, place)

    def spent(lines: Select, *more):
        return (lines.where(SalesLine.currency == currency, SalesLine.customer_ref.is_not(None),
                            SalesLine.line_type.in_(NET_SALES_TYPES))
                .with_only_columns(SalesLine.customer_ref.label("ref"),
                                   func.sum(SalesLine.amount).label("net"), *more)
                .group_by(SalesLine.customer_ref))
    is_sale = SalesLine.line_type == LineType.SALE
    last = cast(func.timezone(tz.key, func.max(SalesLine.transaction_date).filter(is_sale)), Date)
    now = spent(now, last.label("last")).having(func.count().filter(is_sale) > 0).subquery("now")
    before = spent(before).subquery("before")
    lost = _lapsing(session, access, history, end)
    found = (select(now.c.ref, now.c.net, now.c.last, before.c.net.label("previous"),
                    func.count().over().label("total"))
             .join(before, before.c.ref == now.c.ref)
             .where(before.c.net > 0, now.c.net * 100 <= before.c.net * (100 - MIN_DROP_PCT),
                    now.c.ref.not_in(select(lost.c.ref)))
             .subquery("found"))

    change = found.c.net - found.c.previous
    value, type_ = {
        DecliningOrder.CHANGE: (change, "number"),
        DecliningOrder.CHANGE_PCT: (change / found.c.previous, "number"),
        DecliningOrder.CUSTOMER: (func.lower(found.c.ref), "text"),
        DecliningOrder.NET_SALES: (found.c.net, "number"),
        DecliningOrder.PREVIOUS: (found.c.previous, "number"),
        DecliningOrder.LAST_PURCHASE: (found.c.last, "date"),
    }[order]
    if direction is None:       # Las mayores caídas son las cifras más negativas.
        direction = (Direction.ASC if order in (DecliningOrder.CHANGE, DecliningOrder.CHANGE_PCT,
                                                DecliningOrder.CUSTOMER) else Direction.DESC)
    rows, next_cursor = sorted_page(
        session, select(found), value=value, key=found.c.ref, type_=type_, direction=direction,
        limit=limit, after=after, kind=repr(("declining", currency, place, end, order.value)))
    return DecliningPage(
        start, end, other.date_from, other.date_to, None, rows[0].total if rows else 0,
        [DecliningCustomer(r.ref, r.net, r.previous, r.net - r.previous, percent(r.net, r.previous),
                           r.last) for r in rows], next_cursor)


def dropped_products(session: Session, *, access: CompanyAccess, currency: str,
                     customer: str | None = None, place: Place = EVERYWHERE, limit: int = 20,
                     after: str | None = None, order: DroppedOrder = DroppedOrder.NET_SALES,
                     direction: Direction | None = None) -> DroppedPage:
    """Los productos que cada cliente ha dejado de pedir, o los de `customer`, por páginas: sin
    elegir, de más a menos ventas netas."""
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    if covered.last_day is None:
        return DroppedPage(None, 0, [], None)
    end = covered.last_day
    more_work_memory(session)
    tz, history = _of_customers(session, access, currency, covered, place)
    if customer is not None:
        history = history.where(merges.is_one_of(session, access, CodeKind.CUSTOMER, [customer]))
    lines = history.where(SalesLine.product_ref.is_not(None))
    stopped = _once(select(lapsing.stopped(
        lines, session=session, access=access, key=SalesLine.product_ref,
        owner=SalesLine.customer_ref, types=UNIT_TYPES, last_day=end)), "stopped")
    lost = _lapsing(session, access, history, end)
    last = (history.where(SalesLine.line_type == LineType.SALE)
            .with_only_columns(SalesLine.customer_ref.label("ref"), cast(func.timezone(
                tz.key, func.max(SalesLine.transaction_date)), Date).label("day"))
            .group_by(SalesLine.customer_ref))
    last = _once(last, "last")
    kept = [column for column in stopped.c if column.name != "total"]
    # `total`, aquí dentro: fuera, el cursor quitaría las filas de las páginas anteriores.
    found = (select(*kept, func.count().over().label("total"))
             .join(last, last.c.ref == stopped.c.owner)
             .where(last.c.day > stopped.c.last, stopped.c.owner.not_in(select(lost.c.ref))))
    found = _once(found, "found")
    names = ranked_names(lines.where(SalesLine.line_type.in_(UNIT_TYPES)))     # D35.
    names = _once(select(names), "names")
    query = (select(found, names.c.name)
             .outerjoin(names, (names.c.ref == found.c.ref) & (names.c.position == 1)))

    value, type_ = {
        DroppedOrder.NET_SALES: (found.c.net, "number"),
        DroppedOrder.CUSTOMER: (func.lower(found.c.owner), "text"),
        DroppedOrder.NAME: (func.lower(names.c.name), "text"),
        DroppedOrder.USUAL_INTERVAL: (found.c.usual, "number"),
        DroppedOrder.PURCHASE_DAYS: (found.c.purchase_days, "number"),
        DroppedOrder.LAST_PURCHASE: (found.c.last, "date"),
        DroppedOrder.DAYS_WITHOUT: (found.c.days_without, "number"),
    }[order]
    if direction is None:
        direction = (Direction.ASC if order in (DroppedOrder.CUSTOMER, DroppedOrder.NAME)
                     else Direction.DESC)
    # Una fila es un cliente y un producto: el desempate lleva los dos.
    rows, next_cursor = sorted_page(
        session, query, value=value, key=found.c.owner + literal("\x1f") + found.c.ref, type_=type_,
        direction=direction, limit=limit, after=after,
        kind=repr(("dropped", currency, customer, place, end, order.value)))
    return DroppedPage(end, rows[0].total if rows else 0, [
        DroppedProduct(r.owner, r.ref, r.name, r.purchase_days, r.usual, r.last, r.days_without, r.net)
        for r in rows], next_cursor)


def _of_customers(session: Session, access: CompanyAccess, currency: str,
                  covered: indicators.Coverage, place: Place):
    """Toda la historia de los clientes identificados, en una moneda."""
    tz, lines = lines_in_period(session, access, covered.first_day, covered.last_day, place)
    return tz, lines.where(SalesLine.currency == currency, SalesLine.customer_ref.is_not(None))


def _lapsing(session: Session, access: CompanyAccess, history: Select, end: date):
    """Los que se están perdiendo del todo (D76)."""
    stopped = lapsing.stopped(history, session=session, access=access, key=SalesLine.customer_ref,
                              types=NET_SALES_TYPES, last_day=end)
    return _once(select(stopped), "lost")


def _once(query: Select, name: str):
    """La consulta, calculada una sola vez. PostgreSQL no sabe cuántas filas salen de estas reglas
    y, si cree que son pocas, la repetiría por cada fila: 21 s en vez de menos de 1."""
    return query.cte(name).prefix_with("MATERIALIZED")
