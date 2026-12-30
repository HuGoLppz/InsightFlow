"""Formato de los objetivos de ventas en la API (D89). Los importes van como texto."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import TargetScope

Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
Amount = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]


class TargetsIn(BaseModel):
    """Los doce meses de un año de la empresa, desde el mes en que empieza (D114; enero por
    defecto); vacío, ese mes no tiene objetivo."""
    year: int = Field(ge=2, le=9998)
    currency: Currency
    scope: TargetScope = TargetScope.COMPANY
    key: str | None = None      # De la tienda o el vendedor (D122); la empresa no lleva.
    amounts: list[Amount | None] = Field(min_length=12, max_length=12)


class MonthTargetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    month: int
    currency: str
    amount: Decimal


class TargetPlaceOut(BaseModel):
    """Una tienda o un vendedor que puede tener objetivos, o que ya los tiene (D122)."""
    model_config = ConfigDict(from_attributes=True)

    scope: TargetScope
    key: str
    name: str
    has_targets: bool           # Alguno, de cualquier año.


class TargetTotalsOut(BaseModel):
    """Lo que suman los objetivos del año en una moneda; sin ninguno, vacío."""
    model_config = ConfigDict(from_attributes=True)

    currency: str
    company: Decimal | None
    stores: Decimal | None
    sellers: Decimal | None


class YearTargetsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    year: int
    currencies: list[str]
    targets: list[MonthTargetOut]       # Los de quien se pide.
    places: list[TargetPlaceOut]
    totals: list[TargetTotalsOut]


class TargetProgressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    target: Decimal
    net_sales: Decimal
    percent: Decimal
    remaining: Decimal
    excess: Decimal


class TargetPaceOut(BaseModel):
    """Lo que tocaría llevar del objetivo a estas alturas del mes (D127)."""
    model_config = ConfigDict(from_attributes=True)

    expected: Decimal
    difference: Decimal         # Ventas menos lo que tocaría: por delante si es positiva.
    share_pct: Decimal          # Qué parte del mes tocaría llevar.
    method: Literal["last_year", "days"]


class CompanyProgressOut(TargetProgressOut):
    pace: TargetPaceOut | None  # None si el mes no ha empezado.


class PlaceProgressOut(TargetProgressOut):
    scope: TargetScope
    key: str
    name: str


class MonthProgressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    month: date | None
    last_day: date | None
    items: list[CompanyProgressOut]     # Los de la empresa.
    places: list[PlaceProgressOut]      # Los de sus tiendas y vendedores (D122).
