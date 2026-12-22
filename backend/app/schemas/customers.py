"""Formato de la ficha de un cliente en la API (D73). Los importes van como texto."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.geography import SeriesPoint
from app.schemas.indicators import CurrencyIndicatorsOut
from app.schemas.segments import SegmentedCustomerOut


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
    reason: str | None                      # Por qué no entra o no tiene segmento.
