"""Lo que devuelven el buscador y la página de un pedido (D87)."""

import datetime as dt
import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.services.imports.canonical import LineType


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CustomerHitOut(_Out):
    customer_ref: str
    currency: str


class ProductHitOut(_Out):
    product_ref: str
    product_name: str | None
    currency: str


class OrderHitOut(_Out):
    document_id: str
    loads: int


class SearchOut(_Out):
    customers: list[CustomerHitOut]
    products: list[ProductHitOut]
    orders: list[OrderHitOut]


class OrderLineOut(_Out):
    source_row_number: int
    date: dt.date
    line_type: LineType
    product_ref: str | None
    product_name: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    amount: Decimal
    currency: str


class OrderTotalsOut(_Out):
    currency: str
    net_sales: Decimal
    other: Decimal          # Envíos, comisiones y lo que no son ventas netas.


class OrderLoadOut(_Out):
    batch_id: uuid.UUID
    file_name: str
    confirmed_at: dt.datetime
    date: dt.date
    customers: list[str]
    lines: list[OrderLineOut]
    totals: list[OrderTotalsOut]


class OrderOut(_Out):
    number: str
    loads: list[OrderLoadOut]
