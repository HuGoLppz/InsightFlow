"""Formato de la ficha de un cliente (D73) y de los que se están perdiendo (D76) en la API. Los importes van como texto."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.geography import SeriesPoint
from app.schemas.indicators import CurrencyIndicatorsOut
from app.schemas.segments import SegmentedCustomerOut
from app.services.lapsing import Rhythm


class CustomerDetailOut(BaseModel):
    customer_ref: str
    currency: str
    currencies: list[str]           # Todas en las que ha comprado, también fuera del periodo.
    date_from: date
    date_to: date
    indicators: CurrencyIndicatorsOut
    first_purchase: date | None     # Vacías si no compró nada en el periodo.
    last_purchase: date | None
    recency_days: int | None
    granularity: str
    points: list[SeriesPoint]
    definitions: dict[str, str]


class CustomerDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str | None         # Vacío en la fila de las líneas sin documento.
    day: date | None
    is_order: bool                  # Con alguna venta; si no, solo anula, devuelve o descuenta.
    lines: int
    units: Decimal | None
    net_sales: Decimal


class CustomerDocumentPage(BaseModel):
    items: list[CustomerDocumentOut]
    next_cursor: str | None


class CustomerSegmentOut(BaseModel):
    customer: SegmentedCustomerOut | None   # Vacío si no entra en el RFM del periodo.
    group: str | None                       # Cómo se llama su grupo (D128).
    reason: str | None                      # Por qué no entra o no tiene segmento.


class CustomerRhythmOut(BaseModel):
    """Con lo que empieza la ficha (D132): toda la historia, no el periodo."""
    model_config = ConfigDict(from_attributes=True)

    last_day: date | None                   # Hasta dónde se cuentan los días.
    purchase_days: int
    first_purchase: date | None             # Vacías si no ha comprado en ese lugar o moneda.
    last_purchase: date | None
    days_without: int | None
    usual_interval_days: Decimal | None     # Vacío con menos de dos días de compra.
    state: Rhythm | None
    definitions: dict[str, str]


class LapsingCustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_ref: str
    purchase_days: int              # Días distintos con alguna compra.
    usual_interval_days: Decimal    # Mediana de los días entre compras.
    last_purchase: date
    days_without: int               # Hasta `last_day`.
    net_sales: Decimal              # De los 12 meses hasta su última compra.


class DecliningCustomerOut(BaseModel):
    """Un cliente que compra menos que hace un año (D121)."""
    model_config = ConfigDict(from_attributes=True)

    customer_ref: str
    net_sales: Decimal              # De los últimos 3 meses.
    previous: Decimal               # De los mismos 3 meses del año anterior.
    change: Decimal
    change_pct: Decimal
    last_purchase: date


class DecliningPageOut(BaseModel):
    date_from: date | None
    date_to: date | None
    previous_from: date | None
    previous_to: date | None
    unavailable_reason: str | None  # Por qué no se puede comparar con el año anterior.
    total: int
    items: list[DecliningCustomerOut]
    next_cursor: str | None
    definitions: dict[str, str]


class DroppedProductOut(BaseModel):
    """Un producto que un cliente ha dejado de pedir (D121)."""
    model_config = ConfigDict(from_attributes=True)

    customer_ref: str
    product_ref: str
    product_name: str | None
    purchase_days: int
    usual_interval_days: Decimal
    last_purchase: date
    days_without: int
    net_sales: Decimal              # De los 12 meses hasta su última compra.


class DroppedPageOut(BaseModel):
    last_day: date | None
    total: int
    items: list[DroppedProductOut]
    next_cursor: str | None
    definitions: dict[str, str]


class LapsingPageOut(BaseModel):
    last_day: date | None
    total: int
    items: list[LapsingCustomerOut]
    next_cursor: str | None
    definitions: dict[str, str]
