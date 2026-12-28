"""Formato de la comparación de cada fila con otro periodo (D120)."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class ComparedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    previous: Decimal               # Las ventas netas del otro periodo.
    change: Decimal                 # Las de este menos las del otro.
    change_pct: Decimal | None      # Sin porcentaje si antes eran 0 o negativas (D26).


class OtherPeriodOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date_from: date | None          # Vacías si no se puede comparar.
    date_to: date | None
    unavailable_reason: str | None
    length_warning: str | None      # Aviso si los dos periodos no duran lo mismo (D86).
