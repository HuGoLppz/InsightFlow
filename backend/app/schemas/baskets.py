"""Formato de los productos que se compran juntos (D84)."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class CompanionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_ref: str
    product_name: str | None
    orders_together: int
    confidence_pct: Decimal         # Sobre los pedidos del producto elegido.
    lift: Decimal                   # 1 es lo esperable.


class TogetherOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    product_ref: str
    orders: int                     # Pedidos con algún producto.
    product_orders: int             # Los que llevan el elegido.
    lines_without_order: int
    min_orders: int
    items: list[CompanionOut]       # Como mucho 10, de más a menos lift.
    definitions: dict[str, str]
