"""Formato del registro de actividad en la API (D116)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    user_name: str | None
    action: str
    target: str
    detail: str


class ActivityPage(BaseModel):
    items: list[ActivityOut]
    next_cursor: str | None
