"""La estimación de los próximos meses (D112)."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class MonthEstimateOut(BaseModel):
    month: date
    estimate: Decimal
    low: Decimal
    high: Decimal


class HistoryPointOut(BaseModel):
    month: date
    net_sales: Decimal


class CurrencyForecastOut(BaseModel):
    currency: str
    complete_months: int
    missing_months: int
    last_month: date | None
    history: list[HistoryPointOut]
    months: list[MonthEstimateOut]
    growth_pct: Decimal | None
    margin_pct: Decimal | None
    typical_error_pct: Decimal | None
    past_estimates: int
    notes: list[str]


class ForecastOut(BaseModel):
    by_currency: list[CurrencyForecastOut]
    definitions: dict[str, str]
