"""Formato del margen en la API (D79). Los importes van como texto."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class MarginOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    available: bool                     # Con menos del 50 % de ventas con coste, no.
    cost: Decimal | None
    margin: Decimal | None              # Ventas netas con coste − su coste.
    margin_pct: Decimal | None          # Sobre las ventas netas con coste.
    coverage_pct: Decimal | None        # Parte de las ventas netas que trae coste.
    reason: str | None                  # Por qué no está disponible.
