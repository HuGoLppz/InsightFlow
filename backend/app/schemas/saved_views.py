"""Formato de las vistas guardadas en la API (D103)."""

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import ViewScreen

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class SavedViewIn(BaseModel):
    name: Name
    screen: ViewScreen
    params: dict[str, str] = Field(default_factory=dict, max_length=20)
    shared: bool = False


class SavedViewChange(BaseModel):
    name: Name | None = None
    shared: bool | None = None
    params: dict[str, str] | None = Field(None, max_length=20)


class SavedViewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    screen: ViewScreen
    params: dict[str, str]
    shared: bool
    mine: bool
    owner_name: str
    can_delete: bool      # Propia, o compartida y se es propietario o administrador.
