"""Formato de las empresas en la API."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.i18n import _
from app.models import Role
from app.models.company import DEFAULT_TIMEZONE
from app.schemas.indicators import IndicatorOut
from app.schemas.trial import TrialOut
from app.services.access import Permission

CompanyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def _known_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(_("zona horaria desconocida: {value}. Elige una de la lista, "
                           "como Europe/Madrid", value=value)) from None
    return value


TimeZoneName = Annotated[str, AfterValidator(_known_timezone)]


class CompanyCreate(BaseModel):
    name: CompanyName
    # D24: zona en la que los indicadores agrupan por día, semana y mes.
    timezone: TimeZoneName = DEFAULT_TIMEZONE


class CompanyUpdate(BaseModel):
    name: CompanyName | None = None
    timezone: TimeZoneName | None = None
    # D114: 0 = lunes; y el mes, de 1 a 12.
    week_start: int | None = Field(default=None, ge=0, le=6)
    year_start_month: int | None = Field(default=None, ge=1, le=12)
    # D47 a D49: solo el propietario.
    analysts_can_import: bool | None = None


class CompanyMonthOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    net_sales: Decimal
    change: IndicatorOut        # Variación de las ventas netas frente al mes anterior, en %.
    orders: IndicatorOut


class CompanyOverviewOut(BaseModel):
    """Una empresa en el resumen de quien tiene varias (D110)."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    role: Role
    is_example: bool
    month: date | None          # El primer día del último mes completo.
    last_day: date | None       # El último día con ventas.
    last_load_at: datetime | None
    unread_alerts: int
    by_currency: list[CompanyMonthOut]
    comparison_unavailable_reason: str | None


class CompanyOut(BaseModel):
    id: uuid.UUID
    name: str
    timezone: str
    week_start: int         # D114. 0 = lunes.
    year_start_month: int
    role: Role  # El rol del usuario actual en esta empresa.
    analysts_can_import: bool
    # Lo que el usuario actual puede hacer en ella: el frontend no repite la tabla (T29).
    permissions: list[Permission]
    trial: TrialOut | None      # D94. null: la empresa no está en prueba y no caduca.
    is_example: bool            # D92: ventas inventadas; no se importa en ella.
