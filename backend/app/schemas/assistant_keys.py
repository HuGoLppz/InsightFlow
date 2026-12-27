"""Las claves para consultar las cifras desde un asistente de IA (D109)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints


class AssistantKeyCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    include_customers: bool = False


class AssistantKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    include_customers: bool
    created_by_name: str | None
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    # without_owner: quien la creó ya no es propietario de la empresa, y la clave no sirve.
    status: Literal["active", "revoked", "without_owner"]


class AssistantKeyCreated(AssistantKeyOut):
    key: str        # Solo en esta respuesta.
