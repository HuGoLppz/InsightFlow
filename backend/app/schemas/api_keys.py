"""Las claves para subir archivos desde otro programa (D93)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints


class ApiKeyCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    profile_id: uuid.UUID | None = None     # Sin perfil, para las existencias (D140).


class ApiKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: Literal["sales", "stock"]
    profile_id: uuid.UUID | None
    profile_name: str | None
    created_by_name: str | None
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    # without_owner: quien la creó ya no puede gestionar la empresa, y la clave no sirve.
    status: Literal["active", "revoked", "without_owner"]


class ApiKeyCreated(ApiKeyOut):
    key: str        # Solo en esta respuesta.
