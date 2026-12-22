"""Clientes que se están perdiendo: compraban con regularidad y han dejado de hacerlo (D76).

Una regla que se puede explicar, sin aprendizaje automático. En una moneda, entra quien:

- ha comprado en 3 días distintos o más (varios pedidos de un día son una sola compra);
- lleva sin comprar más del doble de su intervalo habitual, la mediana de los días entre
  sus compras, y al menos 30 días;
- lleva menos de 12 meses sin comprar: después ya no se está perdiendo, está perdido.

Los días sin comprar se cuentan hasta el último día con ventas de la empresa, no hasta hoy:
si no, al dejar de importar parecería que se van todos. Mira toda la historia, no un periodo.
Las compras son días con alguna venta, así que no hace falta el número de documento.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Numeric, cast, func, literal, literal_column, or_, select
from sqlalchemy.orm import Session

from app.models import SalesLine
from app.services import indicators
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES
from app.services.pagination import InvalidCursor, decode_cursor, encode_cursor
from app.services.places import EVERYWHERE, Place

MIN_PURCHASE_DAYS = 3
MIN_DAYS_WITHOUT = 30
TIMES_USUAL = 2
_TWELVE_MONTHS = literal_column("interval '12 months'")

DEFINITIONS = {
    "lapsing": f"Clientes que han comprado en {MIN_PURCHASE_DAYS} días distintos o más y llevan "
               "sin comprar más del doble de su intervalo habitual, al menos "
               f"{MIN_DAYS_WITHOUT} días y menos de 12 meses (D76).",
    "usual_interval": "La mediana de los días entre sus compras. Varios pedidos del mismo día "
                      "cuentan como una sola compra.",
    "days_without": "Días desde su última compra hasta el último día con ventas de la empresa. "
                    "Las anulaciones y devoluciones no son compras.",
    "net_sales": "Sus ventas netas (D1) de los 12 meses que terminan el día de su última compra.",
}


@dataclass(frozen=True, slots=True)
class LapsingCustomer:
    customer_ref: str
    purchase_days: int
    usual_interval_days: Decimal
    last_purchase: date
    days_without: int
    net_sales: Decimal


@dataclass(frozen=True, slots=True)
class LapsingPage:
    last_day: date | None           # Hasta dónde se cuentan los días; None si no hay ventas.
    total: int                      # Todos los que cumplen la regla, no solo los de la página.
    items: list[LapsingCustomer]
    next_cursor: str | None


def customers(session: Session, *, access: CompanyAccess, currency: str,
              place: Place = EVERYWHERE, limit: int = 20,
              after: str | None = None) -> LapsingPage:
    """Los clientes que se están perdiendo, de más a menos ventas netas y por páginas."""
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    if covered.last_day is None:
        return LapsingPage(None, 0, [], None)
    last_day = covered.last_day
    tz, query = lines_in_period(session, access, covered.first_day, last_day, place)
    day = cast(func.timezone(tz.key, SalesLine.transaction_date), Date)
    lines = (query.where(SalesLine.currency == currency, SalesLine.customer_ref.is_not(None),
                         SalesLine.line_type.in_(NET_SALES_TYPES))
             .with_only_columns(SalesLine.customer_ref.label("ref"), day.label("day"),
                                (SalesLine.line_type == LineType.SALE).label("is_sale"),
                                func.sum(SalesLine.amount).label("net"))
             .group_by(SalesLine.customer_ref, day, SalesLine.line_type).cte("lines"))

    # Una fila por cliente y día: los pedidos del mismo día ya están juntos.
    purchases = select(lines.c.ref, lines.c.day).where(lines.c.is_sale).subquery()
    gaps = select(purchases.c.ref, purchases.c.day, (
        purchases.c.day - func.lag(purchases.c.day).over(
            partition_by=purchases.c.ref, order_by=purchases.c.day)).label("gap")).subquery()
    last = func.max(gaps.c.day)
    # La mediana de números enteros es entera o acaba en ,5: exacta en coma flotante.
    usual = cast(func.percentile_cont(0.5).within_group(gaps.c.gap), Numeric)
    end = literal(last_day, Date)
    habits = (select(gaps.c.ref, func.count().label("purchase_days"),
                     usual.label("usual"), last.label("last"),
                     (end - last).label("days_without"))
              .group_by(gaps.c.ref)
              .having(func.count() >= MIN_PURCHASE_DAYS, end - last >= MIN_DAYS_WITHOUT,
                      end - last > TIMES_USUAL * usual, last > end - _TWELVE_MONTHS)
              .subquery("habits"))
    spent = (select(habits, func.sum(lines.c.net).label("net"),
                    func.count().over().label("total"))
             .join(lines, (lines.c.ref == habits.c.ref) & (lines.c.day <= habits.c.last)
                   & (lines.c.day > habits.c.last - _TWELVE_MONTHS))
             .group_by(*habits.c).subquery("spent"))

    page = (select(spent).order_by(spent.c.net.desc(), spent.c.ref).limit(limit + 1))
    kind = repr(("lapsing", currency, place, last_day))
    if after is not None:
        net, ref = _cursor(after, kind)
        page = page.where(or_(spent.c.net < net, (spent.c.net == net) & (spent.c.ref > ref)))
    rows = session.execute(page).all()
    more, rows = len(rows) > limit, rows[:limit]
    return LapsingPage(
        last_day=last_day, total=rows[0].total if rows else 0,
        items=[LapsingCustomer(r.ref, r.purchase_days, r.usual, r.last, r.days_without, r.net)
               for r in rows],
        next_cursor=encode_cursor(kind, [str(rows[-1].net), rows[-1].ref]) if more else None)


def _cursor(cursor: str, kind: str) -> tuple[Decimal, str]:
    values = decode_cursor(cursor, kind)
    if len(values) != 2 or not all(isinstance(v, str) for v in values):
        raise InvalidCursor()
    try:
        net = Decimal(values[0])
    except ArithmeticError:
        raise InvalidCursor() from None
    if not net.is_finite():
        raise InvalidCursor()
    return net, values[1]
