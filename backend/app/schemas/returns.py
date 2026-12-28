"""Formato de las devoluciones y los descuentos en la API (D78). Los importes van como texto y
en positivo: son lo que se resta de las ventas."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, computed_field

from app.schemas.margins import MarginOut


class ReturnFigures(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sales: Decimal
    returned: Decimal
    cancelled: Decimal
    sale_lines: int
    rate_pct: Decimal | None            # Sin tasa con menos de 10 ventas.
    price_discounts: Decimal | None     # Sin dato si ninguna venta lo trae.

    @computed_field
    @property
    def undone(self) -> Decimal:
        """Devuelto más anulado: el «Importe» por el que se ordena."""
        return self.returned + self.cancelled


class CurrencyReturnsOut(ReturnFigures):
    currency: str
    discounts: Decimal
    net_sales: Decimal                  # Las del panel (D1).
    undone_without_product: Decimal


class ReturnsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyReturnsOut]
    definitions: dict[str, str]


class ReturnsPointOut(ReturnFigures):
    period_start: date
    discounts: Decimal


class ReturnsEvolutionOut(BaseModel):
    currency: str
    granularity: str
    points: list[ReturnsPointOut]


class ProductReturnsOut(ReturnFigures):
    product_ref: str
    product_name: str | None            # La descripción más frecuente (D35).


class ProductReturnsPage(BaseModel):
    items: list[ProductReturnsOut]
    next_cursor: str | None


class CategoryReturnsOut(ReturnFigures):
    key: str                            # «label:<texto>», o «none» sin categoría.
    category: str | None


class CategoryReturnsList(BaseModel):
    currency: str
    categories: list[CategoryReturnsOut]


class PromotionOut(BaseModel):
    """Un cupón o una promoción, con los pedidos enteros en los que se usó (D123)."""
    key: str                            # «label:<texto>», o «none» para lo descontado sin motivo.
    name: str | None
    orders: int | None                  # Sin dato si alguna línea no tiene número de pedido.
    discounts: Decimal                  # En su propia línea.
    price_discounts: Decimal | None     # Ya restados en el precio: no se suman a los otros.
    net_sales: Decimal
    average_order_value: Decimal | None
    margin: MarginOut | None = None


class CurrencyPromotionsOut(BaseModel):
    currency: str
    promoted_orders: int                # Con alguna promoción, contados una sola vez.
    promoted_net_sales: Decimal
    promotions: list[PromotionOut]


class PromotionsOut(BaseModel):
    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyPromotionsOut]
    definitions: dict[str, str]
