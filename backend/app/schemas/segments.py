"""Formato de los segmentos en la API (D31 y D32).

Los importes y las medianas van como texto en el JSON, para no perder precisión.
"""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class SpreadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    median: Decimal
    min: Decimal
    max: Decimal


class GroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int                 # 1 es el de menos valor mediano.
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
    last_purchase: date
    recency_days: int
    frequency: int
    monetary: Decimal
    r_score: int
    f_score: int
    m_score: int
    segment: int | None         # Vacío si no hay segmentos.


class SegmentedCustomerPage(BaseModel):
    items: list[SegmentedCustomerOut]
    next_cursor: str | None
