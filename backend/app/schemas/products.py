"""Formato del análisis de productos en la API (D34, D35). Los importes van como texto."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.compare import ComparedOut, OtherPeriodOut
from app.schemas.geography import SeriesPoint
from app.schemas.margins import MarginOut


class CurrencyProductsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    products: int
    net_sales: Decimal                  # Suma de los productos: sin descuentos (D34).
    discounts: Decimal
    lines_without_product: int
    net_sales_without_product: Decimal
    margin: MarginOut | None = None      # Null si la empresa no tiene ningún coste (D79).
    compared: ComparedOut | None = None      # Solo si se pide comparar (D120).


class ProductSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    country: str | None
    region: str | None
    by_currency: list[CurrencyProductsOut]
    definitions: dict[str, str]
    comparison: OtherPeriodOut | None = None


class ProductSalesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_ref: str
    product_name: str | None        # La descripción más frecuente (D35).
    names: int                      # Descripciones distintas en lo consultado.
    net_sales: Decimal
    units: Decimal | None           # Sin dato si alguna línea no tiene cantidad.
    abc_group: str | None = None    # «a», «b» o «c» (D82); None si no entra en el reparto.
    margin: MarginOut | None = None
    compared: ComparedOut | None = None      # Solo si se pide comparar (D120).


class ProductPage(BaseModel):
    items: list[ProductSalesOut]
    next_cursor: str | None


class ProductEvolutionOut(BaseModel):
    currency: str
    product_ref: str
    country: str | None
    region: str | None
    granularity: str
    points: list[SeriesPoint]


class ComparedProductOut(BaseModel):
    product_ref: str
    product_name: str | None
    net_sales: Decimal
    units: Decimal | None
    share_pct: Decimal | None       # Sobre las ventas netas de todos los productos (D54).
    points: list[SeriesPoint]


class ProductComparisonOut(BaseModel):
    currency: str
    country: str | None
    region: str | None
    granularity: str
    products: list[ComparedProductOut]      # En el orden pedido.
    definitions: dict[str, str]


class CategorySalesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str                        # «label:<texto>», o «none» para las líneas sin categoría.
    category: str | None            # La forma más frecuente del texto (D55).
    products: int
    net_sales: Decimal
    units: Decimal | None
    share_pct: Decimal | None
    margin: MarginOut | None = None
    compared: ComparedOut | None = None      # Solo si se pide comparar (D120).


class CurrencyCategoriesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    net_sales: Decimal              # Suma de las categorías: sin descuentos (D34).
    discounts: Decimal
    categories: list[CategorySalesOut]
    margin: MarginOut | None = None
    compared: ComparedOut | None = None      # Solo si se pide comparar (D120).


class CategoriesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    country: str | None
    region: str | None
    by_currency: list[CurrencyCategoriesOut]
    definitions: dict[str, str]
    comparison: OtherPeriodOut | None = None


class ComparedCategoryOut(BaseModel):
    key: str
    points: list[SeriesPoint]


class CategoryComparisonOut(BaseModel):
    currency: str
    country: str | None
    region: str | None
    granularity: str
    categories: list[ComparedCategoryOut]   # En el orden pedido.
