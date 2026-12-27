"""Estimación de las ventas netas de los 3 próximos meses (D112).

Cada mes se estima con el mismo mes del año anterior, corregido por el crecimiento reciente:
los últimos 12 meses completos frente a los 12 anteriores, limitado entre −50 % y +50 %. El
margen sale de los errores que la misma cuenta habría cometido en el pasado, parándose en cada
mes anterior y usando solo lo que se sabía entonces (origen móvil). Cada moneda aparte (D24),
solo meses completos y solo con 24 o más. `docs/FORECASTING.md` compara la cuenta con otras.
"""

from __future__ import annotations

import math
from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from statistics import median

from sqlalchemy.orm import Session

from app.i18n import _, texts
from app.services import alerts, indicators
from app.services.access import CompanyAccess
from app.services.indicators import Granularity
from app.services.places import EVERYWHERE, Place

HORIZON = 3
MIN_MONTHS = 24
GROWTH_LIMITS = (Decimal("0.5"), Decimal("1.5"))
MIN_GROWTH_MONTHS = 3       # Con menos, al mirar el pasado no se corrige por el crecimiento.
MIN_RELATIVE_ERRORS = 6     # Con menos, el margen va en importe y no en porcentaje.
COVERED = Decimal("0.8")    # El margen abarca 8 de cada 10 errores pasados.

_CENT, _TENTH = Decimal("0.01"), Decimal("0.1")

DEFINITIONS = texts({
    "estimate": "Estimación, no una cifra real: las ventas netas del mismo mes del año anterior, "
                "corregidas por el crecimiento reciente (los últimos 12 meses completos frente a "
                "los 12 anteriores, entre −50 % y +50 %).",
    "interval": "Margen probable. La misma cuenta se repite parándose en cada mes del pasado, sin "
                "mirar lo que vino después; en 8 de cada 10 de esas pruebas, la cifra real quedó "
                "dentro de un margen así.",
    "typical_error": "Error habitual: en la mitad de las pruebas con el pasado, la estimación se "
                     "desvió menos que este porcentaje.",
})


@dataclass(frozen=True, slots=True)
class MonthEstimate:
    month: date | None
    estimate: Decimal
    low: Decimal
    high: Decimal


@dataclass(frozen=True, slots=True)
class Projection:
    months: list[MonthEstimate]
    growth_pct: Decimal | None          # La corrección aplicada. None: sin corregir.
    margin_pct: Decimal | None          # None: el margen va en importe.
    typical_error_pct: Decimal | None
    past_estimates: int
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class HistoryPoint:
    month: date
    net_sales: Decimal


@dataclass(frozen=True, slots=True)
class CurrencyForecast:
    currency: str
    complete_months: int
    missing_months: int                 # Los que faltan para poder estimar.
    last_month: date | None             # El último completo.
    history: list[HistoryPoint]         # Los 12 últimos completos, reales.
    months: list[MonthEstimate]
    growth_pct: Decimal | None = None
    margin_pct: Decimal | None = None
    typical_error_pct: Decimal | None = None
    past_estimates: int = 0
    notes: list[str] = field(default_factory=list)


def estimates(values: Sequence[Decimal], horizon: int = HORIZON) -> tuple[list[Decimal], Decimal | None]:
    """Los `horizon` meses que siguen a `values` (12 o más) y el factor de crecimiento usado,
    None si no se ha podido medir."""
    n = len(values)
    growth = None
    window = min(12, n - 12)
    if window >= MIN_GROWTH_MONTHS:
        before = sum(values[n - window - 12:n - 12])
        if before > 0:
            growth = sum(values[n - window:]) / before
    factor = Decimal(1) if growth is None else min(max(growth, GROWTH_LIMITS[0]), GROWTH_LIMITS[1])
    return ([max(values[n + step - 13], Decimal(0)) * factor for step in range(1, horizon + 1)],
            None if growth is None else factor)


def project(values: Sequence[Decimal]) -> Projection:
    """La estimación a partir de meses completos seguidos, del más antiguo al más reciente."""
    n = len(values)
    if n < MIN_MONTHS:
        raise ValueError(_("hacen falta {months} meses completos", months=MIN_MONTHS))
    # Origen móvil: lo que habría estimado cada vez, solo con los meses de antes.
    pairs = [(estimate, values[origin + step])
             for origin in range(12, n)
             for step, estimate in enumerate(estimates(values[:origin])[0])
             if origin + step < n]
    relative = [abs(actual - estimate) / estimate for estimate, actual in pairs if estimate > 0]
    spread = _covering(relative) if len(relative) >= MIN_RELATIVE_ERRORS else None
    absolute = _covering([abs(actual - estimate) for estimate, actual in pairs])

    found, factor = estimates(values)
    months = []
    for estimate in found:
        width = estimate * spread if spread is not None and estimate > 0 else absolute
        months.append(MonthEstimate(None, _money(estimate),
                                    _money(max(estimate - width, Decimal(0))),
                                    _money(estimate + width)))

    notes = []
    before = sum(values[n - 24:n - 12])
    if before <= 0:
        notes.append(_("Los 12 meses anteriores suman cero o menos: no se corrige por el "
                     "crecimiento."))
    elif not GROWTH_LIMITS[0] <= sum(values[n - 12:]) / before <= GROWTH_LIMITS[1]:
        notes.append(_("El cambio reciente es muy brusco: se limita la corrección a entre −50 % y "
                     "+50 %. Toma la estimación con cautela."))
    if any(value <= 0 for value in values):
        notes.append(_("Hay meses con ventas de cero o negativas: el error puede ser mayor, y un "
                     "mes que el año anterior fue negativo se estima en 0."))
    return Projection(
        months,
        growth_pct=None if factor is None else ((factor - 1) * 100).quantize(_TENTH),
        margin_pct=None if spread is None else (spread * 100).quantize(_TENTH),
        typical_error_pct=(None if len(relative) < MIN_RELATIVE_ERRORS
                           else (median(relative) * 100).quantize(_TENTH)),
        past_estimates=len(pairs), notes=notes)


def forecast(session: Session, *, access: CompanyAccess,
             place: Place = EVERYWHERE) -> list[CurrencyForecast]:
    """La de cada moneda con ventas. Un mes está completo como en los avisos (D111): los datos
    de la moneda empiezan el día 1 o antes y los de la empresa llegan a su último día."""
    covered = indicators.coverage_by_currency(session, access=access)
    if not covered:
        return []
    last_day = max(last for _, last in covered.values())
    result = []
    for currency, (first_day, _last) in sorted(covered.items()):
        month = alerts.last_complete_month(first_day, last_day)
        start = first_day if first_day.day == 1 else _add_months(first_day.replace(day=1), 1)
        if month is None or month < start:
            result.append(CurrencyForecast(currency, 0, MIN_MONTHS, None, [], []))
            continue
        starts = indicators.period_starts(start, month, Granularity.MONTH)
        series = indicators.evolution(
            session, access=access, date_from=start,
            date_to=month.replace(day=monthrange(month.year, month.month)[1]),
            granularity=Granularity.MONTH, place=place)
        found = next((dict(s.points) for s in series if s.currency == currency), {})
        values = [found.get(s, Decimal(0)) for s in starts]
        history = [HistoryPoint(s, v) for s, v in zip(starts[-12:], values[-12:])]
        if len(values) < MIN_MONTHS:
            result.append(CurrencyForecast(currency, len(values), MIN_MONTHS - len(values),
                                           month, history, []))
            continue
        projection = project(values)
        result.append(CurrencyForecast(
            currency, len(values), 0, month, history,
            [MonthEstimate(_add_months(month, i), m.estimate, m.low, m.high)
             for i, m in enumerate(projection.months, start=1)],
            projection.growth_pct, projection.margin_pct, projection.typical_error_pct,
            projection.past_estimates, projection.notes))
    return result


def _covering(errors: list[Decimal]) -> Decimal:
    """El menor error que no supera `COVERED` de ellos."""
    return sorted(errors)[math.ceil(COVERED * len(errors)) - 1]


def _money(value: Decimal) -> Decimal:
    return value.quantize(_CENT)


def _add_months(month: date, count: int) -> date:
    index = month.year * 12 + month.month - 1 + count
    return date(index // 12, index % 12 + 1, 1)
