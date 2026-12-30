"""Formato de los segmentos en la API (D31 y D32).

Los importes y las medianas van como texto en el JSON, para no perder precisión.
"""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.compare import ComparedOut, OtherPeriodOut


class SpreadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    median: Decimal
    min: Decimal
    max: Decimal


class GroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int                 # 1 es el de menos valor mediano.
    name: str                   # En qué se distingue de los demás (D128).
    customers: int
    share: Decimal              # % de los clientes segmentados.
    recency: SpreadOut          # Días desde la última compra.
    frequency: SpreadOut        # Pedidos.
    monetary: SpreadOut         # Ventas netas por cliente.
    net_sales: Decimal
    net_sales_share: Decimal    # % de las ventas netas de los clientes segmentados.
    silhouette: float | None


class OverallOut(BaseModel):
    """Todos los clientes segmentados juntos, para comparar cada grupo."""
    model_config = ConfigDict(from_attributes=True)

    customers: int
    recency: SpreadOut
    frequency: SpreadOut
    monetary: SpreadOut
    net_sales: Decimal


class LimitationOut(BaseModel):
    title: str
    text: str


class SegmentsOut(BaseModel):
    currency: str
    available: bool
    reason: str | None          # Por qué no hay segmentos.
    k: int | None
    customers: int | None
    silhouette: float | None
    stability: float | None
    overall: OverallOut | None
    groups: list[GroupOut]
    limitations: list[LimitationOut]
    definitions: dict[str, str]


class SegmentedCustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_ref: str
    last_purchase: date | None  # Vacías, como las puntuaciones, si solo compró en el otro periodo.
    recency_days: int | None
    frequency: int
    monetary: Decimal
    r_score: int | None
    f_score: int | None
    m_score: int | None
    segment: int | None         # Vacío si no hay segmentos.
    compared: ComparedOut | None = None      # Solo si se pide comparar (D120).


class SegmentedCustomerPage(BaseModel):
    items: list[SegmentedCustomerOut]
    next_cursor: str | None
    comparison: OtherPeriodOut | None = None
