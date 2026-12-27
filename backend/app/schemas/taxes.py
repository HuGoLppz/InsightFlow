"""Formato del resumen de impuestos en la API (D101). Los importes van como texto."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class TaxFigures(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    base: Decimal                       # Ventas netas sin impuestos (D1).
    tax: Decimal
    total: Decimal


class RateTaxesOut(TaxFigures):
    rate: Decimal | None                # En porcentaje; sin él, «Sin tipo».


class CountryTaxesOut(RateTaxesOut):
    country_key: str
    country_code: str | None
    country_label: str | None           # Solo en los países sin código ISO.


class UntaxedSalesOut(BaseModel):
    """Ventas de las que no se sabe el impuesto: no son una base al 0 %."""
    model_config = ConfigDict(from_attributes=True)

    country_key: str
    country_code: str | None
    country_label: str | None
    net_sales: Decimal


class PeriodTaxesOut(TaxFigures):
    start: date                         # El día 1 del mes o del trimestre.
    untaxed: Decimal
    rows: list[CountryTaxesOut]
    untaxed_rows: list[UntaxedSalesOut]


class CurrencyTaxesOut(TaxFigures):
    currency: str
    net_sales: Decimal                  # Las del panel: base + untaxed.
    untaxed: Decimal
    shipping: Decimal
    shipping_tax: Decimal | None        # Sin dato si no se sabe el de alguno.
    rates: list[RateTaxesOut]
    periods: list[PeriodTaxesOut]


class TaxesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    date_from: date
    date_to: date
    granularity: str
    by_currency: list[CurrencyTaxesOut]
    definitions: dict[str, str]
