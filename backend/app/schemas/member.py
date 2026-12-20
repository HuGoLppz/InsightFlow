"""Formato de los miembros de una empresa en la API."""

import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models import Role


class MemberOut(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str
    role: Role
    joined_at: datetime     # Desde cuándo tiene acceso a la empresa.


class MemberUpdate(BaseModel):
    role: Role
