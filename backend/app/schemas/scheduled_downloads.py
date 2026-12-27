"""Formato de las descargas programadas en la API (D113)."""

import uuid

from pydantic import BaseModel, ConfigDict

from app.models import ReportFrequency


class DownloadIn(BaseModel):
    frequency: ReportFrequency


class DownloadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    view_id: uuid.UUID
    frequency: ReportFrequency
    has_customers: bool


class DownloadsOut(BaseModel):
    # Si quien pregunta puede programarlas; si no, por qué.
    available: bool
    reason: str | None
    email: str
    max: int
    items: list[DownloadOut]
