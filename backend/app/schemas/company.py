"""Formato de las empresas en la API."""

import uuid
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BaseModel, StringConstraints

from app.models import Role
from app.models.company import DEFAULT_TIMEZONE
from app.schemas.trial import TrialOut
from app.services.access import Permission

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
    # D47 a D49: solo el propietario.
    analysts_can_import: bool | None = None


class CompanyOut(BaseModel):
    id: uuid.UUID
    name: str
    timezone: str
    role: Role  # El rol del usuario actual en esta empresa.
    analysts_can_import: bool
    # Lo que el usuario actual puede hacer en ella: el frontend no repite la tabla (T29).
    permissions: list[Permission]
    trial: TrialOut | None      # D94. null: la empresa no está en prueba y no caduca.
    is_example: bool            # D92: ventas inventadas; no se importa en ella.
