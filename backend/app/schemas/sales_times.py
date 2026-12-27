"""Respuesta de «Horarios»: ventas por día de la semana y hora (D81)."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class _FiguresOut(_Out):
    net_sales: Decimal
    orders: int | None
    avg_net_sales: Decimal | None
    avg_orders: Decimal | None


class TimesWeekdayOut(_FiguresOut):
    weekday: int                        # 0 = lunes.
    days: int


class TimesCellOut(_FiguresOut):
    weekday: int
    hour: int


class TimesSlotOut(_Out):
    weekday: int
    hour: int | None
    value: Decimal


class TimesRankingOut(_Out):
    best: list[TimesSlotOut]
    worst: list[TimesSlotOut]


class TimesHighlightsOut(_Out):
    net_sales: TimesRankingOut
    orders: TimesRankingOut | None


class CurrencyTimesOut(_Out):
    currency: str
    net_sales: Decimal
    orders: int | None
    has_hours: bool
    timed_share_pct: Decimal | None     # De las ventas netas, cuánto trae la hora.
    days: list[TimesWeekdayOut]
    hours: list[int]
    cells: list[TimesCellOut]
    highlights: TimesHighlightsOut


class SalesTimesOut(_Out):
    date_from: date
    date_to: date
    timezone: str
    by_currency: list[CurrencyTimesOut]
    definitions: dict[str, str]
