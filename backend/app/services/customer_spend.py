"""Cuánto gasta un cliente en sus primeros 3, 6 y 12 meses (IMPROVEMENTS.md, mejora 30; D85).

- Los grupos son los de la retención (D77): el mes de la primera compra en la moneda.
- «A los N meses»: las ventas netas (D1) del mes de la primera compra y de los N − 1 meses
  naturales siguientes, entre todos los clientes del grupo, volvieran o no.
- Solo se da con 10 clientes o más y con el mes N terminado. Lo que no se sabe no se estima.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesLine
from app.services import indicators
from app.services.access import CompanyAccess
from app.services.analysis import lines_in_period, local_period_start
from app.services.cohorts import MAX_COHORTS, MIN_CUSTOMERS
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, Granularity, period_starts
from app.services.new_customers import SHORT_HISTORY_DAYS, history_from
from app.services.places import EVERYWHERE, Place

HORIZONS = (3, 6, 12)

DEFINITIONS = texts({
    "window": "«En 3 meses» es el mes natural de la primera compra y los 2 siguientes; «en 6», ese "
              "y los 5 siguientes; «en 12», ese y los 11. Son los mismos meses de «Cuántos "
              "clientes vuelven». El primero suele estar empezado cuando el cliente llega.",
    "who": "Ventas netas (D1) entre todos los clientes identificados del grupo, también los que no "
           "volvieron. Las devoluciones restan. La cifra de arriba junta todos los grupos que se "
           "pueden medir, y cada uno pesa según sus clientes.",
    "complete": "Solo los grupos de {min_customers} clientes o más y con todos sus meses "
                "terminados. Lo que aún no se puede saber no se estima.",
    "history": "Nadie sabe qué compró un cliente antes del primer día con datos: en los grupos que "
               "empiezan con menos de {history_days} días de historia, muchos ya eran "
               "clientes y suelen gastar más que uno nuevo.",
}, min_customers=MIN_CUSTOMERS, history_days=SHORT_HISTORY_DAYS)


@dataclass(frozen=True, slots=True)
class Spend:
    months: int
    average: Decimal | None
    reason: str | None              # «small» o «incomplete» si no hay cifra.


@dataclass(frozen=True, slots=True)
class SpendCohort:
    month: date
    customers: int
    short_history: bool
    spend: list[Spend]


@dataclass(frozen=True, slots=True)
class SpendTotal:
    months: int
    average: Decimal | None
    customers: int
    cohorts: int
    short_history: bool             # Algún grupo de los sumados es del principio de los datos.


@dataclass(frozen=True, slots=True)
class CustomerSpend:
    last_day: date | None
    history_from: date | None
    summary: list[SpendTotal]
    cohorts: list[SpendCohort]


def _money(total: Decimal, customers: int) -> Decimal:
    return (total / customers).quantize(Decimal("0.01"), ROUND_HALF_UP)


def customer_spend(session: Session, *, access: CompanyAccess, currency: str,
                   place: Place = EVERYWHERE) -> CustomerSpend:
    """Los grupos del más antiguo al más reciente (los 24 últimos) y el resumen de todos."""
    empty = [SpendTotal(months, None, 0, 0, False) for months in HORIZONS]
    covered = indicators.coverage(session, access=access)     # Comprueba el permiso.
    if covered.last_day is None:
        return CustomerSpend(None, None, empty, [])
    last_day = covered.last_day
    tz, lines = lines_in_period(session, access, covered.first_day, last_day, place)
    ref = SalesLine.customer_ref
    raw = (lines.where(SalesLine.currency == currency, SalesLine.line_type.in_(NET_SALES_TYPES),
                       ref.is_not(None))
           .with_only_columns(ref.label("ref"),
                              local_period_start(Granularity.MONTH, tz).label("month"),
                              SalesLine.amount.label("amount"),
                              (SalesLine.line_type == LineType.SALE).label("sale"))
           .subquery())
    active = (select(raw.c.ref, raw.c.month, func.sum(raw.c.amount).label("amount"),
                     func.bool_or(raw.c.sale).label("bought"))
              .group_by(raw.c.ref, raw.c.month).subquery())
    grouped = select(
        active.c.month, active.c.amount,
        func.min(active.c.month).filter(active.c.bought).over(partition_by=active.c.ref)
        .label("cohort")).subquery()
    sizes: dict[date, int] = {}
    amounts: dict[date, dict[int, Decimal]] = defaultdict(dict)
    for cohort, month, total, customers in session.execute(
            select(grouped.c.cohort, grouped.c.month, func.sum(grouped.c.amount), func.count())
            .where(grouped.c.month >= grouped.c.cohort)     # Sin compras no hay grupo (NULL).
            .group_by(grouped.c.cohort, grouped.c.month)):
        offset = (month.year - cohort.year) * 12 + month.month - cohort.month
        amounts[cohort][offset] = total
        if offset == 0:
            sizes[cohort] = customers
    if not sizes:
        return CustomerSpend(last_day, None, empty, [])

    since = history_from(session, access, tz, [currency])[currency]
    starts = period_starts(min(sizes), last_day, Granularity.MONTH)
    # El último mes con datos solo está terminado si acaban en su último día.
    finished = len(starts) - (0 if (last_day + timedelta(days=1)).day == 1 else 1)
    totals = {months: [Decimal("0"), 0, 0, False] for months in HORIZONS}
    cohorts = []
    for position, start in enumerate(starts):
        size = sizes.get(start, 0)
        short = (start - since).days < SHORT_HISTORY_DAYS
        spend = []
        for months in HORIZONS:
            if size < MIN_CUSTOMERS:
                spend.append(Spend(months, None, "small"))
            elif position + months > finished:
                spend.append(Spend(months, None, "incomplete"))
            else:
                total = sum((amounts[start].get(i, Decimal("0")) for i in range(months)),
                            Decimal("0"))
                spend.append(Spend(months, _money(total, size), None))
                kept = totals[months]
                kept[0] += total
                kept[1] += size
                kept[2] += 1
                kept[3] |= short
        cohorts.append(SpendCohort(start, size, short, spend))
    summary = [SpendTotal(months, _money(total, n) if n else None, n, groups, short)
               for months, (total, n, groups, short) in totals.items()]
    return CustomerSpend(last_day, since, summary, cohorts[-MAX_COHORTS:])
