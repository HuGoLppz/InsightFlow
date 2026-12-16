"""Formato de las empresas en la API."""

import uuid
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.models import Role

CompanyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class CompanyCreate(BaseModel):
    name: CompanyName


class CompanyOut(BaseModel):
    id: uuid.UUID
    name: str
    role: Role  # El rol del usuario actual en esta empresa.
