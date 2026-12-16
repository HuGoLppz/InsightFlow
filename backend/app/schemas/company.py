"""Formato de las empresas en la API."""

import uuid

from pydantic import BaseModel

from app.models import Role


class CompanyOut(BaseModel):
    id: uuid.UUID
    name: str
    role: Role  # El rol del usuario actual en esta empresa.
