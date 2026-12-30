"""Las ventas del periodo sumadas día a día, junto a las del otro periodo y al objetivo (D131).

- Un periodo que empieza el día 1 y cabe en un mes enseña el mes entero: del otro periodo, también
  los días que faltan por llegar, y el objetivo de la empresa si no hay filtros.
- Los demás se comparan día a día: el primero con el primero, y así.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import accumulate

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.i18n import texts
from app.models import SalesTarget, TargetScope
from app.services import indicators
from app.services.access import CompanyAccess
from app.services.compare import Compare
from app.services.indicators import Granularity, OtherPeriod, check_period
from app.services.places import EVERYWHERE, Place
from app.services.targets import month_end

_ZERO = Decimal("0")

DEFINITIONS = texts({
    "pace": "Las ventas netas de cada día, sumadas a las de los días anteriores del periodo.",
})


@dataclass(frozen=True, slots=True)
class Point:
    day: date
    previous_day: date | None
    net_sales: Decimal | None       # Desde el primer día; None si ese día aún no tiene datos.
    previous: Decimal | None


@dataclass(frozen=True, slots=True)
class CurrencyPace:
    currency: str
    points: list[Point]
    difference: Decimal | None      # El último día con datos, frente al mismo del otro periodo.
    since: date | None              # Desde qué día va siempre por encima, o siempre por debajo.
    target: Decimal | None


@dataclass(frozen=True, slots=True)
class Pace:
    whole_month: bool
    comparison: OtherPeriod | None
    by_currency: list[CurrencyPace]


def pace(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
         place: Place = EVERYWHERE, compare: Compare | None = None) -> Pace:
    check_period(date_from, date_to)
    last_day = indicators.coverage(session, access=access).last_day     # Comprueba el permiso.
    other = compare.period(session, access, date_from, date_to) if compare else None
    whole_month = date_from.day == 1 and date_to <= month_end(date_from)
    end = month_end(date_from) if whole_month else date_to
    known = min(date_to, last_day) if last_day else date_from - timedelta(days=1)
    now = _by_day(session, access, date_from, known, place)
    before: dict = {}
    start = other.date_from if other else None
    if start is not None:
        until = other.date_to
        if whole_month and start.day == 1 and until <= month_end(start):
            until = max(until, min(month_end(start), last_day))
        before = _by_day(session, access, start, until, place)
    length = max((end - date_from).days + 1, *(len(values) for values in before.values()), 0)
    targets = {} if place or not whole_month else dict(session.execute(
        select(SalesTarget.currency, SalesTarget.amount).where(
            SalesTarget.company_id == access.company_id, SalesTarget.month == date_from,
            SalesTarget.scope == TargetScope.COMPANY)).all())

    blocks = []
    for currency in sorted(now.keys() | before.keys()):
        mine = now.get(currency) or [_ZERO] * max((known - date_from).days + 1, 0)
        theirs = None if start is None else before.get(currency) or [_ZERO]
        blocks.append(CurrencyPace(
            currency,
            [Point(date_from + timedelta(days=i), start and start + timedelta(days=i),
                   mine[i] if i < len(mine) else None,
                   theirs[i] if theirs and i < len(theirs) else None) for i in range(length)],
            *_lead(mine, theirs, date_from), targets.get(currency)))
    return Pace(whole_month, other, blocks)


def _by_day(session: Session, access: CompanyAccess, start: date, end: date,
            place: Place) -> dict[str, list[Decimal]]:
    """Lo que se lleva vendido cada día, por moneda."""
    if end < start:
        return {}
    return {series.currency: list(accumulate(amount for _, amount in series.points))
            for series in indicators.evolution(session, access=access, date_from=start, date_to=end,
                                               granularity=Granularity.DAY, place=place)}


def _lead(mine: list[Decimal], theirs: list[Decimal] | None,
          first: date) -> tuple[Decimal | None, date | None]:
    """La diferencia del último día con datos y desde cuándo tiene ese signo."""
    if not mine or theirs is None:
        return None, None
    # Un mes más corto se queda con su total: el 29 de febrero, frente al 28.
    gaps = [value - theirs[min(i, len(theirs) - 1)] for i, value in enumerate(mine)]
    if gaps[-1] == 0:
        return gaps[-1], None
    since = len(gaps) - 1
    while since and gaps[since - 1] * gaps[-1] > 0:
        since -= 1
    return gaps[-1], first + timedelta(days=since)
