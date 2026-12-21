"""Formato de las ventas por país en la API (D36). Los importes van como texto."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class CountrySalesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # Clave para pedir la evolución del país o filtrar los productos: el código ISO,
    # «label:<texto>» si no tiene código, o «none» para las líneas sin país.
    key: str
    country_code: str | None
    country_label: str | None       # Solo en los grupos sin código ISO.
    net_sales: Decimal
    share_pct: Decimal | None       # Sin porcentaje si el total es 0 o negativo.
    orders: int | None              # Sin dato si alguna venta no tiene documento.
    customers: int


class CurrencyCountriesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    net_sales: Decimal
    countries: list[CountrySalesOut]


class CountriesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyCountriesOut]
    definitions: dict[str, str]


class SeriesPoint(BaseModel):
    period_start: date
    net_sales: Decimal


class CountryEvolutionOut(BaseModel):
    currency: str
    country: str
    granularity: str
    points: list[SeriesPoint]


class RegionSalesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # Las dos claves para pedir la evolución: la del país, como en CountrySalesOut, y la de
    # la región, «label:<texto>» o «none» para las líneas sin región.
    country_key: str
    country_code: str | None
    country_label: str | None
    key: str
    region: str | None              # La forma más frecuente del texto (D56).
    net_sales: Decimal
    share_pct: Decimal | None
    orders: int | None
    customers: int


class CurrencyRegionsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    net_sales: Decimal
    regions: list[RegionSalesOut]


class RegionsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyRegionsOut]
    definitions: dict[str, str]


class RegionEvolutionOut(BaseModel):
    currency: str
    country: str
    region: str
    granularity: str
    points: list[SeriesPoint]
