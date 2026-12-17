"""Formato del análisis de productos en la API (D34, D35). Los importes van como texto."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.geography import SeriesPoint


class CurrencyProductsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    products: int
    net_sales: Decimal                  # Suma de los productos: sin descuentos (D34).
    discounts: Decimal
    lines_without_product: int
    net_sales_without_product: Decimal


class ProductSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    country: str | None
    by_currency: list[CurrencyProductsOut]
    definitions: dict[str, str]


class ProductSalesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_ref: str
    product_name: str | None        # La descripción más frecuente (D35).
    names: int                      # Descripciones distintas en lo consultado.
    net_sales: Decimal
    units: Decimal | None           # Sin dato si alguna línea no tiene cantidad.


class ProductPage(BaseModel):
    items: list[ProductSalesOut]
    next_cursor: str | None


class ProductEvolutionOut(BaseModel):
    currency: str
    product_ref: str
    country: str | None
    granularity: str
    points: list[SeriesPoint]
