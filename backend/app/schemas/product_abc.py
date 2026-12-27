"""Formato de los grupos de productos A, B y C (D82)."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.services.product_abc import AbcGroup


class GroupShareOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    group: AbcGroup
    products: int
    products_pct: Decimal           # Sobre todos los productos del periodo.
    net_sales: Decimal
    share_pct: Decimal              # Sobre las ventas de los que entran en el reparto.


class ProductGroupsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    products: int
    groups: list[GroupShareOut]     # A, B y C; vacío si no hay reparto.
    excluded_products: int          # Con ventas netas de 0 o negativas.
    excluded_net_sales: Decimal
    definitions: dict[str, str]
