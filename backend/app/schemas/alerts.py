"""Formato de los avisos en la API (D111). Los importes van como texto."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class AlertOut(BaseModel):
    id: uuid.UUID
    kind: Literal["sales_drop", "returns_up", "no_data"]
    currency: str                   # Vacía en no_data.
    period: date                    # El primer día del mes o, en no_data, el último con ventas.
    created_at: datetime
    read: bool                      # Si lo ha visto quien pregunta.
    value: Decimal | None = None        # Ventas netas o devoluciones del mes.
    reference: Decimal | None = None    # Las del mes anterior o lo habitual.
    change_pct: Decimal | None = None   # Solo en sales_drop.
    months: int | None = None           # Con cuántos meses se calcula lo habitual.
    days: int | None = None             # En no_data, los días sin datos.


class AlertList(BaseModel):
    items: list[AlertOut]
    unread: int


class AlertsRead(BaseModel):
    ids: list[uuid.UUID] = Field(max_length=200)
