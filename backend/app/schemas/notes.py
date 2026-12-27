"""Formato de las notas de los gráficos en la API (D104)."""

import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

NoteText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]


class NoteIn(BaseModel):
    date_from: date
    date_to: date       # El mismo día que date_from si es de un solo día.
    text: NoteText


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    date_from: date
    date_to: date
    text: str
    author_name: str | None
    can_edit: bool
