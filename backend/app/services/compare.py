"""Comparar cada fila de una lista con otro periodo (D120).

El otro periodo se elige como en el panel (`indicators.other_period`). Lo que se vendió en él y
no en el elegido también sale, con 0: así las diferencias de las filas suman la del total.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.i18n import _, day
from app.services import indicators, margins
from app.services.access import CompanyAccess
from app.services.export import Column, Kind
from app.services.indicators import Comparison, OtherPeriod

_ZERO = Decimal("0")


@dataclass(frozen=True, slots=True)
class Compare:
    """Con qué se pide comparar. Las fechas solo valen con `Comparison.CUSTOM`."""
    kind: Comparison
    date_from: date | None = None
    date_to: date | None = None

    def period(self, session: Session, access: CompanyAccess, date_from: date,
               date_to: date) -> OtherPeriod:
        return indicators.other_period(
            session, access=access, date_from=date_from, date_to=date_to, compare=self.kind,
            compare_from=self.date_from, compare_to=self.date_to)


@dataclass(frozen=True, slots=True)
class Compared:
    """Las ventas netas del otro periodo y cuánto han cambiado."""
    previous: Decimal
    change: Decimal
    change_pct: Decimal | None      # D26: None si antes eran 0 o negativas.


def compared(now: Decimal, before: Decimal) -> Compared:
    return Compared(before, now - before, percent(now, before))


def with_other_sum(session: Session, access: CompanyAccess, compare: Compare | None,
                   date_from: date, date_to: date, now: Decimal,
                   net_sales: Callable[[date, date], Decimal]
                   ) -> tuple[OtherPeriod | None, Compared | None]:
    """Una sola cifra comparada: el otro periodo, si se pide, y el cambio, si se puede comparar."""
    other = compare.period(session, access, date_from, date_to) if compare else None
    if other is None or other.date_from is None:
        return other, None
    return other, compared(now, net_sales(other.date_from, other.date_to))


def percent(now, before) -> Decimal | None:
    """D26: sin redondear; se redondea al mostrar."""
    return (Decimal(now) - before) / Decimal(before) * 100 if before > 0 else None


def columns(title: str, kind: Kind) -> list[Column]:
    """Las de una cifra comparada, para una descarga: antes, la diferencia y la variación."""
    return [Column(_("{figure} (antes)", figure=title), kind),
            Column(_("{figure} (diferencia)", figure=title), kind),
            Column(_("{figure} (variación %)", figure=title), Kind.NUMBER)]


def rounded(pct: Decimal | None) -> Decimal | None:
    return None if pct is None else pct.quantize(Decimal("0.1"), ROUND_HALF_UP)


def described(other: OtherPeriod) -> list[tuple[str, str]]:
    """Con qué se compara, para la hoja de información de una descarga."""
    if other.unavailable_reason:
        return [(_("Comparado con"), _("Sin comparación: {reason}", reason=other.unavailable_reason))]
    found = [(_("Comparado con"), _("Del {start} al {end}", start=day(other.date_from),
                                    end=day(other.date_to)))]
    return [*found, (_("Aviso"), other.length_warning)] if other.length_warning else found


def with_other_period(session: Session, access: CompanyAccess, compare: Compare | None,
                      date_from: date, date_to: date, calculate: Callable, *,
                      rows: str | None = None, key: Callable | None = None,
                      empty_row: dict | None = None, empty_block: dict | None = None):
    """El resultado de `calculate(desde, hasta)`, por monedas, con cada fila comparada.

    `rows` es la lista de filas de cada moneda, si la hay; `key`, lo que identifica a una; y `empty_row` y
    `empty_block`, las cifras de lo que no tiene ventas en el periodo, además de las netas.
    """
    result = calculate(date_from, date_to)
    if compare is None:
        return result
    other = compare.period(session, access, date_from, date_to)
    result = replace(result, comparison=other)
    if other.date_from is None:
        return result
    before = {b.currency: b for b in calculate(other.date_from, other.date_to).by_currency}
    now = {b.currency: b for b in result.by_currency}
    blocks = []
    for currency in sorted(now | before):
        old = before.get(currency)
        block = now.get(currency) or replace(
            old, net_sales=_ZERO, **({rows: []} if rows else {}), **_empty(old, empty_block or {}))
        block = replace(block, compared=compared(block.net_sales, old.net_sales if old else _ZERO))
        blocks.append(block)
        if rows is None:
            continue
        old_rows = {key(row): row for row in getattr(old, rows)} if old else {}
        items = []
        for row in getattr(block, rows):
            match = old_rows.pop(key(row), None)
            items.append(replace(row, compared=compared(
                row.net_sales, match.net_sales if match else _ZERO)))
        items += [replace(row, net_sales=_ZERO, compared=compared(_ZERO, row.net_sales),
                          **_empty(row, empty_row)) for row in old_rows.values()]
        items.sort(key=lambda row: -row.net_sales)      # Estable: los empates, como estaban.
        blocks[-1] = replace(block, **{rows: items})
    return replace(result, by_currency=blocks)


def _empty(row, figures: dict) -> dict:
    """Sin ventas: las cifras dadas y, si hay costes, el margen de no vender nada."""
    if getattr(row, "margin", None) is None:
        return figures
    return figures | {"margin": margins.margin_of(_ZERO, _ZERO, _ZERO, 0)}
