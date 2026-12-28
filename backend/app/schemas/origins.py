"""Formato de las ventas por tienda, canal, vendedor, proveedor y marca en la API (D80 y D105).
Los importes van como texto."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.compare import ComparedOut, OtherPeriodOut
from app.schemas.margins import MarginOut
from app.services.places import Dimension


class OriginSalesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # Clave para filtrar cualquier análisis con el parámetro de su dimensión: «label:<texto>», o
    # «none» para las ventas sin ese dato.
    key: str
    name: str | None                # La forma más frecuente del texto; null, sin ese dato.
    net_sales: Decimal
    share_pct: Decimal | None       # Sin porcentaje si el total es 0 o negativo.
    orders: int | None              # Sin dato si alguna venta no tiene documento.
    units: Decimal | None           # Sin dato si alguna línea no tiene cantidad.
    average_order_value: Decimal | None
    customers: int
    margin: MarginOut | None = None      # Null si la empresa no tiene ningún coste (D79).
    compared: ComparedOut | None = None      # Solo si se pide comparar (D120).


class CurrencyOriginsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    net_sales: Decimal
    origins: list[OriginSalesOut]
    margin: MarginOut | None = None
    compared: ComparedOut | None = None      # Solo si se pide comparar (D120).


class OriginsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    dimension: Dimension
    by_currency: list[CurrencyOriginsOut]
    definitions: dict[str, str]
    comparison: OtherPeriodOut | None = None


class OriginValueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str | None


class DimensionValuesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dimension: Dimension
    values: list[OriginValueOut]    # Por nombre; «none», al final y solo si hay ventas sin él.


class OriginValuesOut(BaseModel):
    dimensions: list[DimensionValuesOut]    # Solo las que tienen algún dato.
