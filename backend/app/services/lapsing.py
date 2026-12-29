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

import statistics
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Numeric, Select, and_, cast, func, literal, literal_column, select
from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.models import CodeKind, Company, SalesLine
from app.services import indicators, merges
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period
from app.services.errors import NotFound
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES
from app.services.pagination import Direction, sorted_page
from app.services.places import EVERYWHERE, Place
from app.services.sales import counted_sales_lines

MIN_PURCHASE_DAYS = 3
MIN_DAYS_WITHOUT = 30
TIMES_USUAL = 2
_TWELVE_MONTHS = literal_column("interval '12 months'")

DEFINITIONS = texts({
    "lapsing": "Clientes que han comprado en {purchase_days} días distintos o más y llevan "
               "sin comprar más del doble de su intervalo habitual, al menos "
               "{days_without} días y menos de 12 meses.",
    "usual_interval": "La mediana de los días entre sus compras. Varios pedidos del mismo día "
                      "cuentan como una sola compra.",
    "days_without": "Días desde su última compra hasta el último día con ventas de la empresa. "
                    "Las anulaciones y devoluciones no son compras.",
    "net_sales": "Sus ventas netas de los 12 meses que terminan el día de su última compra.",
}, purchase_days=MIN_PURCHASE_DAYS, days_without=MIN_DAYS_WITHOUT)


RHYTHM_DEFINITIONS = texts({
    "usual_interval": "La mediana de los días entre sus compras. Varios pedidos del mismo día "
                      "cuentan como una sola compra.",
    "days_without": "Días desde su última compra hasta el último día con ventas de la empresa. "
                    "Las anulaciones y devoluciones no son compras.",
    "state": "Es normal en él hasta el doble de su intervalo habitual, y siempre con menos de "
             "{days_without} días. Hacen falta compras en {purchase_days} días distintos o más para saberlo. Es la "
             "misma regla que en los clientes que se pierden.",
}, purchase_days=MIN_PURCHASE_DAYS, days_without=MIN_DAYS_WITHOUT)


class Rhythm(StrEnum):
    """Si lo que lleva sin comprar es normal en ese cliente (D132)."""
    FIRST = "first"         # Un solo día de compra: no hay intervalo.
    FEW = "few"             # Dos: aún no se sabe cuál es su costumbre.
    USUAL = "usual"
    LATE = "late"           # Cumple D76: se está perdiendo.
    GONE = "gone"           # Lo mismo, pero hace ya 12 meses o más.


@dataclass(frozen=True, slots=True)
class CustomerRhythm:
    last_day: date | None
    purchase_days: int = 0
    first_purchase: date | None = None
    last_purchase: date | None = None
    days_without: int | None = None
    usual_interval_days: Decimal | None = None
    state: Rhythm | None = None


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


class LapsingOrder(StrEnum):
    NET_SALES = "net_sales"
    CUSTOMER = "customer"
    USUAL_INTERVAL = "usual_interval"
    PURCHASE_DAYS = "purchase_days"
    LAST_PURCHASE = "last_purchase"
    DAYS_WITHOUT = "days_without"


def stopped(lines: Select, *, session: Session, access: CompanyAccess, key, types,
            last_day: date, owner=None):
    """La regla de D76 sobre lo que diga `key` (un cliente o un producto): quienes la cumplen,
    como subconsulta (ref, purchase_days, usual, last, days_without, net, total).

    `lines` son las líneas de toda la historia, ya de una moneda y con `key`; `types`, los
    tipos que cuentan en las ventas netas. Con `owner` (el cliente de un producto), la regla
    se mira en cada pareja, y la subconsulta lleva también `owner` (D121). Compra o venta es un
    día con alguna línea de venta.
    """
    tz = ZoneInfo(session.get(Company, access.company_id).timezone)
    day = cast(func.timezone(tz.key, SalesLine.transaction_date), Date)
    who = [key.label("ref")] if owner is None else [owner.label("owner"), key.label("ref")]
    lines = (lines.where(SalesLine.line_type.in_(types))
             .with_only_columns(*who, day.label("day"),
                                (SalesLine.line_type == LineType.SALE).label("is_sale"),
                                func.sum(SalesLine.amount).label("net"))
             .group_by(*(column.element for column in who), day, SalesLine.line_type).cte())
    names = [column.name for column in who]

    # Una fila por `key` y día: los pedidos del mismo día ya están juntos.
    purchases = select(*(lines.c[n] for n in names), lines.c.day).where(lines.c.is_sale).subquery()
    gaps = select(*(purchases.c[n] for n in names), purchases.c.day, (
        purchases.c.day - func.lag(purchases.c.day).over(
            partition_by=[purchases.c[n] for n in names], order_by=purchases.c.day)).label("gap")).subquery()
    last = func.max(gaps.c.day)
    # La mediana de números enteros es entera o acaba en ,5: exacta en coma flotante.
    usual = cast(func.percentile_cont(0.5).within_group(gaps.c.gap), Numeric)
    end = literal(last_day, Date)
    habits = (select(*(gaps.c[n] for n in names), func.count().label("purchase_days"),
                     usual.label("usual"), last.label("last"),
                     (end - last).label("days_without"))
              .group_by(*(gaps.c[n] for n in names))
              .having(func.count() >= MIN_PURCHASE_DAYS, end - last >= MIN_DAYS_WITHOUT,
                      end - last > TIMES_USUAL * usual, last > end - _TWELVE_MONTHS)
              .subquery("habits"))
    return (select(habits, func.sum(lines.c.net).label("net"),
                   func.count().over().label("total"))
            .join(lines, and_(*(lines.c[n] == habits.c[n] for n in names)) & (lines.c.day <= habits.c.last)
                  & (lines.c.day > habits.c.last - _TWELVE_MONTHS))
            .group_by(*habits.c).subquery("spent"))


def customers(session: Session, *, access: CompanyAccess, currency: str,
              place: Place = EVERYWHERE, limit: int = 20,
              after: str | None = None, order: LapsingOrder = LapsingOrder.NET_SALES,
              direction: Direction | None = None) -> LapsingPage:
    """Los clientes que se están perdiendo, por páginas: sin elegir, de más a menos ventas
    netas. Los empates van por identificador (T55)."""
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    if covered.last_day is None:
        return LapsingPage(None, 0, [], None)
    last_day = covered.last_day
    _tz, query = lines_in_period(session, access, covered.first_day, last_day, place)
    query = query.where(SalesLine.currency == currency, SalesLine.customer_ref.is_not(None))
    spent = stopped(query, access=access, session=session, key=SalesLine.customer_ref,
                    types=NET_SALES_TYPES, last_day=last_day)

    value, type_ = {
        LapsingOrder.NET_SALES: (spent.c.net, "number"),
        LapsingOrder.CUSTOMER: (func.lower(spent.c.ref), "text"),
        LapsingOrder.USUAL_INTERVAL: (spent.c.usual, "number"),
        LapsingOrder.PURCHASE_DAYS: (spent.c.purchase_days, "number"),
        LapsingOrder.LAST_PURCHASE: (spent.c.last, "date"),
        LapsingOrder.DAYS_WITHOUT: (spent.c.days_without, "number"),
    }[order]
    if direction is None:
        direction = Direction.ASC if order is LapsingOrder.CUSTOMER else Direction.DESC
    rows, next_cursor = sorted_page(
        session, select(spent), value=value, key=spent.c.ref, type_=type_, direction=direction,
        limit=limit, after=after, kind=repr(("lapsing", currency, place, last_day, order.value)))
    return LapsingPage(
        last_day=last_day, total=rows[0].total if rows else 0,
        items=[LapsingCustomer(r.ref, r.purchase_days, r.usual, r.last, r.days_without, r.net)
               for r in rows],
        next_cursor=next_cursor)


def rhythm(session: Session, *, access: CompanyAccess, customer: str, currency: str,
           place: Place = EVERYWHERE) -> CustomerRhythm:
    """Cada cuánto compra un cliente y si lo que lleva sin comprar es normal en él: la regla de
    `stopped`, mirada en uno solo. NotFound si no tiene ventas en la empresa."""
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    mine = merges.is_one_of(session, access, CodeKind.CUSTOMER, [customer])
    if not session.scalar(select(counted_sales_lines(access).where(
            mine, SalesLine.line_type.in_(NET_SALES_TYPES)).exists())):
        raise NotFound(_("este cliente no tiene ventas confirmadas en la empresa"))
    tz, lines = lines_in_period(session, access, covered.first_day, covered.last_day, place)
    day = cast(func.timezone(tz.key, SalesLine.transaction_date), Date)
    days = list(session.scalars(
        lines.where(mine, SalesLine.currency == currency, SalesLine.line_type == LineType.SALE)
        .with_only_columns(day).distinct().order_by(day)))
    if not days:
        return CustomerRhythm(covered.last_day)
    without = (covered.last_day - days[-1]).days
    gaps = [(after - before).days for before, after in zip(days, days[1:])]
    usual = Decimal(statistics.median(gaps)) if gaps else None
    if len(days) < MIN_PURCHASE_DAYS:
        state = Rhythm.FEW if gaps else Rhythm.FIRST
    elif without < MIN_DAYS_WITHOUT or without <= TIMES_USUAL * usual:
        state = Rhythm.USUAL
    else:
        a_year_ago = indicators.year_before(covered.last_day)
        state = Rhythm.LATE if days[-1] > a_year_ago else Rhythm.GONE
    return CustomerRhythm(covered.last_day, len(days), days[0], days[-1], without, usual, state)
