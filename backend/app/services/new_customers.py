"""Clientes nuevos y recurrentes (InsightFlow.md §7.4, D37).

Entran los clientes identificados con al menos una venta en el periodo, por moneda.
Es nuevo quien hace en el periodo su primera venta de toda la historia confirmada
en esa moneda; recurrente, quien ya había comprado antes. Los días son los de la
zona horaria de la empresa.

Como nadie sabe qué compró un cliente antes de la primera fecha con datos, cada
moneda dice desde cuándo hay historia y avisa si antes del periodo hay poca.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, and_, cast, func, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, local_period_start, share
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, Granularity, period_starts, week_start_of
from app.services.places import EVERYWHERE, Place
from app.services.sales import counted_sales_lines

# Con menos días de historia antes del periodo se avisa (D37).
SHORT_HISTORY_DAYS = 90

DEFINITIONS = texts({
    "customers": "Clientes identificados con al menos una venta en el periodo, por moneda.",
    "new": "Nuevo: su primera venta en esta moneda, en toda la historia confirmada, es del "
           "periodo (D37).",
    "returning": "Recurrente: ya había comprado antes de que empezara el periodo.",
    "net_sales": "Ventas netas del periodo de los clientes del grupo: ventas + anulaciones + "
                 "devoluciones + descuentos (D1).",
    "net_sales_share": "Ventas netas del grupo / ventas netas de nuevos y recurrentes × 100. "
                       "Sin porcentaje si esa suma es 0 o negativa.",
    "history": "Nadie sabe qué compró un cliente antes del primer día con ventas confirmadas: "
               "si antes del periodo hay menos de 90 días de historia, muchos recurrentes "
               "pueden contar como nuevos.",
    "evolution": "En cada día, semana o mes, de los clientes con alguna venta: nuevo es quien "
                 "hizo en él su primera venta; recurrente, quien ya había comprado antes de "
                 "que empezara.",
})


@dataclass(frozen=True, slots=True)
class CustomerGroup:
    customers: int
    share_pct: Decimal | None           # Del total de clientes que entran.
    net_sales: Decimal
    net_sales_share_pct: Decimal | None


@dataclass(frozen=True, slots=True)
class CurrencyNewReturning:
    currency: str
    history_from: date                  # Primer día con ventas confirmadas en la moneda.
    history_days: int                   # Días de historia antes del periodo.
    short_history: bool
    new: CustomerGroup
    returning: CustomerGroup


@dataclass(frozen=True, slots=True)
class NewReturningSummary:
    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyNewReturning]


@dataclass(frozen=True, slots=True)
class EvolutionPoint:
    period_start: date
    new_customers: int
    returning_customers: int


def _local_day(tz):
    return cast(func.timezone(tz.key, SalesLine.transaction_date), Date)


def _first_sales(access: CompanyAccess, tz, place: Place):
    """Día de la primera venta confirmada de cada cliente en cada moneda, en ese lugar (D67)."""
    lines = place.limit(counted_sales_lines(access)).where(
        SalesLine.line_type == LineType.SALE, SalesLine.customer_ref.is_not(None))
    return (lines.with_only_columns(SalesLine.currency, SalesLine.customer_ref,
                                    func.min(_local_day(tz)).label("first_day"))
            .group_by(SalesLine.currency, SalesLine.customer_ref)
            .subquery("first_sales"))


def summary(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
            place: Place = EVERYWHERE) -> NewReturningSummary:
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    is_sale = SalesLine.line_type == LineType.SALE
    per_customer = (
        lines.where(SalesLine.customer_ref.is_not(None))
        .with_only_columns(
            SalesLine.currency, SalesLine.customer_ref,
            func.coalesce(func.sum(SalesLine.amount).filter(
                SalesLine.line_type.in_(NET_SALES_TYPES)), 0).label("net_sales"))
        .group_by(SalesLine.currency, SalesLine.customer_ref)
        .having(func.bool_or(is_sale))
        .subquery("per_customer"))
    first = _first_sales(access, tz, place)
    is_new = (first.c.first_day >= date_from).label("is_new")
    rows = session.execute(
        select(per_customer.c.currency, is_new, func.count(), func.sum(per_customer.c.net_sales))
        .join(first, and_(first.c.currency == per_customer.c.currency,
                          first.c.customer_ref == per_customer.c.customer_ref))
        .group_by(per_customer.c.currency, is_new)).all()

    groups: dict[str, dict[bool, tuple[int, Decimal]]] = {}
    for currency, new, count, net in rows:
        groups.setdefault(currency, {})[new] = (count, net)
    history = history_from(session, access, tz, list(groups))

    blocks = []
    for currency in sorted(groups):
        new_count, new_net = groups[currency].get(True, (0, Decimal("0")))
        old_count, old_net = groups[currency].get(False, (0, Decimal("0")))
        customers, net = new_count + old_count, new_net + old_net
        days = max(0, (date_from - history[currency]).days)
        blocks.append(CurrencyNewReturning(
            currency=currency, history_from=history[currency], history_days=days,
            short_history=days < SHORT_HISTORY_DAYS,
            new=CustomerGroup(new_count, share(Decimal(new_count), Decimal(customers)),
                              new_net, share(new_net, net)),
            returning=CustomerGroup(old_count, share(Decimal(old_count), Decimal(customers)),
                                    old_net, share(old_net, net))))
    return NewReturningSummary(timezone=tz.key, date_from=date_from, date_to=date_to,
                               by_currency=blocks)


def history_from(session: Session, access: CompanyAccess, tz,
                  currencies: list[str]) -> dict[str, date]:
    """Primer día con alguna línea confirmada (de cualquier tipo) en cada moneda.

    De toda la empresa, también con filtro: si hay datos desde entonces, se sabe que en
    ese lugar no se había vendido antes."""
    if not currencies:
        return {}
    query = (counted_sales_lines(access).where(SalesLine.currency.in_(currencies))
             .with_only_columns(SalesLine.currency, func.min(_local_day(tz)))
             .group_by(SalesLine.currency))
    return dict(session.execute(query).all())


def evolution(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
              date_to: date, granularity: Granularity,
              place: Place = EVERYWHERE) -> list[EvolutionPoint]:
    tz, lines = lines_in_period(session, access, date_from, date_to, place)
    period_start = local_period_start(granularity, tz, week_start_of(session, access)).label("period_start")
    active = (lines.where(SalesLine.currency == currency, SalesLine.line_type == LineType.SALE,
                          SalesLine.customer_ref.is_not(None))
              .with_only_columns(period_start, SalesLine.customer_ref)
              .distinct()
              .subquery("active"))
    first = _first_sales(access, tz, place)
    is_new = (first.c.first_day >= active.c.period_start).label("is_new")
    rows = session.execute(
        select(active.c.period_start, is_new, func.count())
        .join(first, and_(first.c.currency == currency,
                          first.c.customer_ref == active.c.customer_ref))
        .group_by(active.c.period_start, is_new)).all()

    counts: dict[tuple[date, bool], int] = {(start, new): n for start, new, n in rows}
    return [EvolutionPoint(start, counts.get((start, True), 0), counts.get((start, False), 0))
            for start in period_starts(date_from, date_to, granularity,
                         week_start_of(session, access))]
