"""Formato de las existencias en la API (D102)."""

from app.i18n import Translated
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class StockOptions(BaseModel):
    """Qué columna es cada cosa y cómo leer el archivo. Lo que falte, se detecta."""
    model_config = ConfigDict(extra="forbid")

    columns: dict[str, str]
    encoding: Annotated[str, Field(min_length=1)] | None = None
    csv_delimiter: Annotated[str, Field(min_length=1, max_length=1)] | None = None
    skip_rows: Annotated[int, Field(ge=0, le=1000)] | None = None
    sheet_name: Annotated[str, Field(min_length=1)] | None = None
    decimal_separator: Literal[",", "."] | None = None
    currency: Annotated[str, StringConstraints(to_upper=True, pattern=r"^[A-Za-z]{3}$")] | None = None


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class StockInspectionOut(_Out):
    format: Literal["csv", "xlsx"]
    sheets: list[str]
    sheet_name: str | None
    encoding: str | None
    csv_delimiter: str | None
    skip_rows: int
    columns: list[str]
    sample_rows: list[list[str | None]]
    suggestions: dict[str, str]
    remembered: bool            # Las sugerencias son las columnas de la última foto.
    decimal_separator: Literal[",", "."]
    default_currency: str
    today: date


class StockIssueOut(_Out):
    row: int
    column: str
    message: Translated


class StockPreviewItemOut(_Out):
    product_ref: str
    product_name: str | None
    store: str | None
    quantity: Decimal
    unit_cost: Decimal | None


class StockPreviewOut(_Out):
    rows: int
    rows_with_errors: int
    repeated_rows: int
    products: int
    negative_products: int
    issues: list[StockIssueOut]     # Las primeras 100.
    items: list[StockPreviewItemOut]     # Los primeros 20.


class StockSnapshotOut(_Out):
    id: uuid.UUID
    snapshot_date: date
    filename: str
    currency: str
    created_at: datetime
    created_by: str | None
    uploaded_with_key: str | None = None     # D140.


class StockItemOut(_Out):
    product_ref: str
    product_name: str | None
    category: str | None
    quantity: Decimal
    unit_cost: Decimal | None
    currency: str | None
    cost_source: Literal["file", "sales"] | None
    value: Decimal | None
    units_sold: Decimal | None
    coverage_days: Decimal | None
    sell_through: Decimal | None
    stopped: bool
    running_out: bool
    negative: bool
    last_sale_date: date | None
    days_without_sale: int | None
    never_sold: bool


class StockMissingOut(_Out):
    product_ref: str
    product_name: str | None
    category: str | None
    units_sold: Decimal | None


class StockMoneyOut(_Out):
    currency: str
    value: Decimal


class StockChoiceOut(_Out):
    key: str
    name: str | None


class StockOut(_Out):
    coverage_days: int
    snapshot: StockSnapshotOut | None
    history_days: int
    days_used: int | None
    last_sale_date: date | None
    sales_behind: bool
    stores: list[StockChoiceOut]
    categories: list[StockChoiceOut]
    products: int
    units: Decimal
    value: list[StockMoneyOut]
    stopped_value: list[StockMoneyOut]
    stopped_products: int
    negative_products: int
    products_without_value: int
    costs_from_sales: int
    items: list[StockItemOut]
    missing: list[StockMissingOut]
    definitions: dict[str, str]


class StockProductOut(_Out):
    snapshot_date: date | None          # None si no hay ninguna foto.
    item: StockItemOut | None           # None si el producto no está en la foto.
    days_used: int | None


class ReorderItemOut(_Out):
    product_ref: str
    product_name: str | None
    supplier_key: str
    supplier: str | None
    quantity: Decimal
    daily_units: Decimal
    days_left: Decimal
    order: int
    sold_out: bool
    cost: Decimal | None
    currency: str | None


class ReorderSupplierOut(_Out):
    key: str
    name: str | None
    lead_days: int
    own_lead: bool
    products: int
    units: int
    cost: dict[str, Decimal]        # Por moneda.
    without_cost: int


class ReorderOut(_Out):
    """Qué pedir (D143)."""
    snapshot_date: date | None
    days_used: int | None
    safety_days: int
    cover_days: int
    suppliers: list[ReorderSupplierOut]
    items: list[ReorderItemOut]
    definitions: dict[str, str]


class LeadTimeIn(BaseModel):
    supplier: Annotated[str, Field(min_length=1, max_length=500)]
    days: Annotated[int, Field(ge=1, le=365)] | None      # Vacío: el de todos.
