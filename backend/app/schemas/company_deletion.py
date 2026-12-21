"""Formato del borrado de una empresa en la API (D61)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CompanyDeletionIn(BaseModel):
    password: str
    name: str       # El nombre de la empresa, para confirmar cuál se borra.


class PendingDeletionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    company_id: uuid.UUID
    name: str
    timezone: str
    delete_after: datetime      # Hasta entonces se puede cancelar.
