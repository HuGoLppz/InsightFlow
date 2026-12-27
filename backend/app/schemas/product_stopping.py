"""Formato de los productos que se están parando (D83)."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class StoppingProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_ref: str
    product_name: str | None
    sale_days: int
    usual_interval_days: Decimal
    last_sale: date
    days_without: int
    net_sales: Decimal              # De los 12 meses anteriores a su última venta.


class StoppingPageOut(BaseModel):
    last_day: date | None           # Hasta dónde se cuentan los días.
    total: int
    items: list[StoppingProductOut]
    next_cursor: str | None
    definitions: dict[str, str]
