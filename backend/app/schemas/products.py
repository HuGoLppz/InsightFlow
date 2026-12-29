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
    """Un producto: sus cifras, su modelo y su evolución (D132)."""
    currency: str
    product_ref: str
    product_name: str | None
    net_sales: Decimal
    units: Decimal | None
    share_pct: Decimal | None       # Sobre las ventas netas de todos los productos (D54).
    model_key: str | None           # El modelo con el que más se ha vendido (D124); vacío sin él.
    model: str | None
    compared: ComparedOut | None = None      # Solo si se pide comparar (D120).
    comparison: OtherPeriodOut | None = None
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


class ModelSalesOut(BaseModel):
    """Un modelo, con sus tallas y colores juntos (D124)."""
    key: str                        # «label:<texto>», o «none» para las líneas sin modelo.
    model: str | None               # La forma más frecuente del texto (D55).
    products: int
    net_sales: Decimal
    units: Decimal | None
    share_pct: Decimal | None
    margin: MarginOut | None = None
    compared: ComparedOut | None = None


class CurrencyModelsOut(BaseModel):
    currency: str
    net_sales: Decimal              # Suma de los modelos: sin descuentos (D34).
    discounts: Decimal
    models: list[ModelSalesOut]
    margin: MarginOut | None = None
    compared: ComparedOut | None = None


class ModelsOut(BaseModel):
    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyModelsOut]
    definitions: dict[str, str]
    comparison: OtherPeriodOut | None = None


class VariantSalesOut(BaseModel):
    size_key: str
    size: str | None                # Nulo sin ese dato.
    color_key: str
    color: str | None
    products: int
    net_sales: Decimal
    units: Decimal | None
    share_pct: Decimal | None
    stock: Decimal | None           # Nulo si no se puede saber.
    margin: MarginOut | None = None


class ModelDetailOut(BaseModel):
    timezone: str
    date_from: date
    date_to: date
    currency: str
    key: str
    model: str
    net_sales: Decimal
    units: Decimal | None
    stock_date: date | None         # Nulo si no hay ninguna foto de existencias.
    stock: Decimal | None
    variants: list[VariantSalesOut]
    granularity: str
    points: list[SeriesPoint]
    compared: ComparedOut | None = None      # Solo si se pide comparar (D120).
    comparison: OtherPeriodOut | None = None
    definitions: dict[str, str]


class ComparedCategoryOut(BaseModel):
    key: str
    points: list[SeriesPoint]


class CategoryComparisonOut(BaseModel):
    currency: str
    country: str | None
    region: str | None
    granularity: str
    categories: list[ComparedCategoryOut]   # En el orden pedido.
