"""Formato de los indicadores en la API.

Los importes van como texto en el JSON, igual que en el resumen de las cargas,
para no perder precisión.
"""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class IndicatorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    value: Decimal | int | None
    available: bool
    reason: str | None       # Por qué no está disponible.


class CurrencyIndicatorsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    net_sales: IndicatorOut
    orders: IndicatorOut
    units: IndicatorOut
    average_order_value: IndicatorOut


class PeriodIndicatorsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date_from: date
    date_to: date
    by_currency: list[CurrencyIndicatorsOut]


class SummaryOut(BaseModel):
    timezone: str
    current: PeriodIndicatorsOut
    previous: PeriodIndicatorsOut | None
    comparison_unavailable_reason: str | None
    definitions: dict[str, str]


class EvolutionPoint(BaseModel):
    period_start: date
    net_sales: Decimal


class EvolutionSeriesOut(BaseModel):
    currency: str
    points: list[EvolutionPoint]


class EvolutionOut(BaseModel):
    granularity: str
    series: list[EvolutionSeriesOut]
    definition: str
