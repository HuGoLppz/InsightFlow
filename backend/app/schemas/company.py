"""Formato de las empresas en la API."""

import uuid
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BaseModel, StringConstraints

from app.models import Role
from app.models.company import DEFAULT_TIMEZONE

CompanyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def _known_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(f"zona horaria desconocida: {value}. Usa un nombre IANA, como "
                         "Europe/Madrid") from None
    return value


TimeZoneName = Annotated[str, AfterValidator(_known_timezone)]


class CompanyCreate(BaseModel):
    name: CompanyName
    # D24: zona en la que los indicadores agrupan por día, semana y mes.
    timezone: TimeZoneName = DEFAULT_TIMEZONE


class CompanyUpdate(BaseModel):
    name: CompanyName | None = None
    timezone: TimeZoneName | None = None


class CompanyOut(BaseModel):
    id: uuid.UUID
    name: str
    timezone: str
    role: Role  # El rol del usuario actual en esta empresa.
