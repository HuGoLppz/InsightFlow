"""Comparación con otras tiendas (D115)."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class SectorOut(BaseModel):
    id: str
    label: str


class MetricComparisonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    metric: str
    label: str
    definition: str
    money: bool
    own: Decimal | None
    p25: Decimal | None
    median: Decimal | None
    p75: Decimal | None
    quarter: int | None


class CurrencyComparisonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    metrics: list[MetricComparisonOut]


class BenchmarkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sector: str | None
    sectors: list[SectorOut]
    month: date | None
    by_currency: list[CurrencyComparisonOut]


class BenchmarkIn(BaseModel):
    sector: str | None
