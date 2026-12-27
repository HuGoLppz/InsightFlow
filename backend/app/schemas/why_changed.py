"""Formato de «por qué han cambiado las ventas» (D108). Los importes van como texto."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class WhyFiguresOut(BaseModel):
    net_sales: Decimal
    orders: int | None                      # None: alguna venta no tiene número de documento.
    average_order: Decimal | None           # De lo que está en pedidos.
    outside_orders: Decimal | None


class WhySplitOut(BaseModel):
    """Las tres partes suman exactamente el cambio."""
    orders: Decimal
    average_order: Decimal
    outside_orders: Decimal


class WhyItemOut(BaseModel):
    key: str
    name: str | None                        # None: sin ese dato (o un país con código ISO).
    country_code: str | None
    change: Decimal


class WhyBreakdownOut(BaseModel):
    up: list[WhyItemOut]
    down: list[WhyItemOut]
    rest: Decimal


class CurrencyWhyOut(BaseModel):
    currency: str
    current: WhyFiguresOut
    previous: WhyFiguresOut
    change: Decimal
    split: WhySplitOut | None
    split_reason: str | None
    products: WhyBreakdownOut
    categories: WhyBreakdownOut | None
    stores: WhyBreakdownOut | None
    countries: WhyBreakdownOut | None


class WhyChangedOut(BaseModel):
    date_from: date
    date_to: date
    previous_from: date | None
    previous_to: date | None
    reason: str | None                      # Por qué no hay comparación.
    length_warning: str | None
    by_currency: list[CurrencyWhyOut]
    definitions: dict[str, str]
