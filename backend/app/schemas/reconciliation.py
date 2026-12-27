"""Cuadrar con tu programa (D91). Los campos, en services/reconciliation.py."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ReconciliationReasonOut(_Out):
    key: Literal["returns", "discounts", "shipping", "other", "tax"]
    label: str
    explanation: str
    amount: Decimal | None      # null: no se puede calcular con exactitud.
    lines: int
    unknown_lines: int


class ReconciliationBatchOut(_Out):
    batch_id: uuid.UUID
    source_filename: str
    lines: int
    amount: Decimal | None


class ReconciliationCheckOut(_Out):
    key: Literal["duplicates", "pending", "errors", "left_out", "processing"]
    label: str
    explanation: str
    lines: int                  # En «processing», cargas.
    amount: Decimal | None
    batches: list[ReconciliationBatchOut]


class ReconciliationOut(_Out):
    timezone: str
    currency: str
    date_from: date
    date_to: date
    total: Decimal
    net_sales: Decimal
    difference: Decimal         # total − ventas netas.
    reasons: list[ReconciliationReasonOut]
    expected: Decimal           # Ventas netas más los motivos.
    unexplained: Decimal        # total − expected: nunca se reparte.
    matches: bool
    checks: list[ReconciliationCheckOut]
    hints: list[str]
