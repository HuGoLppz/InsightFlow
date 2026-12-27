"""Formato de clientes nuevos y recurrentes (D37) y de la retención (D77) en la API. Los importes van como texto."""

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


class CohortMonthOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customers: int
    share_pct: Decimal | None               # Del tamaño del grupo; None si es pequeño.
    complete: bool                          # False si los datos acaban antes que el mes.


class CohortOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    month: date                             # Mes de la primera compra.
    customers: int
    complete: bool
    short_history: bool                     # Muchos ya podían ser clientes antes de los datos.
    months: list[CohortMonthOut]            # Desde el mes siguiente al de la primera compra.


class RetentionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    last_day: date | None
    history_from: date | None
    cohorts: list[CohortOut]
    definitions: dict[str, str]


class SpendOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    months: int
    average: Decimal | None
    reason: str | None                      # «small» o «incomplete» si no hay cifra.


class SpendCohortOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    month: date
    customers: int
    short_history: bool
    spend: list[SpendOut]


class SpendTotalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    months: int
    average: Decimal | None
    customers: int
    cohorts: int
    short_history: bool


class CustomerSpendOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    last_day: date | None
    history_from: date | None
    summary: list[SpendTotalOut]
    cohorts: list[SpendCohortOut]
    definitions: dict[str, str]


class HorizonOut(BaseModel):
    days: int
    customers: int                          # Los que ya han tenido ese tiempo.
    returned: int
    share_pct: Decimal | None               # Sin porcentaje con menos de 10.


class ReturnDaysBucketOut(BaseModel):
    from_days: int
    to_days: int | None                     # None: sin tope.
    customers: int
    share_pct: Decimal | None


class FirstProductOut(BaseModel):
    product_ref: str
    product_name: str | None
    customers: int
    returned: int
    share_pct: Decimal | None


class SecondProductOut(BaseModel):
    product_ref: str
    product_name: str | None
    customers: int
    share_pct: Decimal | None


class SecondPurchaseOut(BaseModel):
    """De la primera a la segunda compra (D100)."""
    last_day: date | None
    history_from: date | None
    short_history: bool
    customers: int
    returned: int
    horizons: list[HorizonOut]
    median_days: Decimal | None
    distribution: list[ReturnDaysBucketOut]
    average_pct: Decimal | None
    first_products: list[FirstProductOut]
    second_products: list[SecondProductOut]
    definitions: dict[str, str]
