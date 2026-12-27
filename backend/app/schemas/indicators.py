"""Formato de los indicadores en la API.

Los importes van como texto en el JSON, igual que en el resumen de las cargas,
para no perder precisión.
"""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.margins import MarginOut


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


class CurrencyMarginOut(BaseModel):
    currency: str
    current: MarginOut
    previous: MarginOut | None


class SummaryOut(BaseModel):
    timezone: str
    current: PeriodIndicatorsOut
    previous: PeriodIndicatorsOut | None
    comparison_unavailable_reason: str | None
    # Variación en % de cada indicador, por moneda (D26). Vacía sin comparación.
    changes: list[CurrencyIndicatorsOut] | None
    # Aviso si los dos periodos comparados no duran lo mismo (D86).
    length_warning: str | None
    # Coste y margen por moneda (D79); null si la empresa no tiene ningún coste.
    margins: list[CurrencyMarginOut] | None = None
    definitions: dict[str, str]


class CoverageOut(BaseModel):
    """Primer y último día con ventas netas confirmadas, en la zona de la empresa (D27)."""
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    first_day: date | None
    last_day: date | None


class EvolutionPoint(BaseModel):
    period_start: date
    net_sales: Decimal
    margin: MarginOut | None = None


class EvolutionSeriesOut(BaseModel):
    currency: str
    points: list[EvolutionPoint]


class EvolutionOut(BaseModel):
    granularity: str
    series: list[EvolutionSeriesOut]
    definition: str
