"""Formato de las cargas y sus incidencias en la API."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models import BatchStatus
from app.services.imports.issues import Level


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: BatchStatus
    source_filename: str
    source_size_bytes: int
    profile_id: uuid.UUID | None
    # Resumen del importador (IMPORT_FORMAT.md §2.7). Vacío hasta que se procesa.
    summary: dict[str, Any] | None
    failure_reason: str | None
    created_by: uuid.UUID | None
    created_at: datetime
    confirmed_at: datetime | None
    discarded_at: datetime | None
    reverted_at: datetime | None
    # Revertida o descartada: cuándo terminó el borrado de sus líneas y su archivo.
    purged_at: datetime | None


class IssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    level: Level
    code: str
    message: str
    row: int | None      # Fila del archivo; vacía si la incidencia es de toda la carga.
    field: str | None


class IssuePage(BaseModel):
    total: int           # Incidencias que cumplen el filtro, en todas las páginas.
    items: list[IssueOut]
    # Para la página siguiente: se envía como `cursor`. Vacío si no hay más (tarea E7).
    next_cursor: str | None


class BatchPage(BaseModel):
    items: list[BatchOut]
    next_cursor: str | None
