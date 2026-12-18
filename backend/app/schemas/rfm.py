"""Formato del RFM en la API (D28).

Los importes van como texto en el JSON, igual que en los indicadores, para no
perder precisión.
"""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class ScoreGroupOut(BaseModel):
    """Los clientes con una puntuación y el rango de la medida que la da."""
    model_config = ConfigDict(from_attributes=True)

    score: int
    customers: int
    min: Decimal | int | None      # Vacíos si ningún cliente tiene esa puntuación.
    max: Decimal | int | None


class CurrencyRfmOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    available: bool
    reason: str | None                       # Por qué no está disponible.
    customers: int
    # Cobertura (D29): qué parte de las ventas netas y de las líneas tiene cliente.
    net_sales_with_customer_pct: Decimal | None     # Vacío si las ventas netas son 0 o menos.
    lines_with_customer_pct: Decimal
    coverage_warning: str | None
    coverage_note: str | None                # Por qué la cobertura pasa del 100 % (D43).
    excluded_without_sale: int
    excluded_without_positive_value: int
    lines_without_customer: int
    net_sales_without_customer: Decimal
    recency: list[ScoreGroupOut]
    frequency: list[ScoreGroupOut]
    monetary: list[ScoreGroupOut]


class RfmSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyRfmOut]
    definitions: dict[str, str]


class CustomerRfmOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_ref: str
    last_purchase: date
    recency_days: int
    frequency: int
    monetary: Decimal
    r_score: int
    f_score: int
    m_score: int


class CustomerRfmPage(BaseModel):
    items: list[CustomerRfmOut]
    # Para la página siguiente: se envía como `cursor`. Vacío si no hay más.
    next_cursor: str | None
