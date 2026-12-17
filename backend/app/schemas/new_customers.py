"""Formato de clientes nuevos y recurrentes en la API (D37). Los importes van como texto."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class CustomerGroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customers: int
    share_pct: Decimal | None               # Del total de clientes que entran.
    net_sales: Decimal
    net_sales_share_pct: Decimal | None     # Sin porcentaje si la suma de los dos es 0 o negativa.


class CurrencyNewReturningOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    history_from: date                      # Primer día con ventas confirmadas en la moneda.
    history_days: int                       # Días de historia antes del periodo.
    short_history: bool                     # Menos de 90: muchos recurrentes pueden contar como nuevos.
    new: CustomerGroupOut
    returning: CustomerGroupOut


class NewReturningOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyNewReturningOut]
    definitions: dict[str, str]


class NewReturningPoint(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    period_start: date
    new_customers: int
    returning_customers: int


class NewReturningEvolutionOut(BaseModel):
    currency: str
    granularity: str
    points: list[NewReturningPoint]
