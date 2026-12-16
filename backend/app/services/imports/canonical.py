"""Modelo canónico: el formato interno común a todas las empresas.

Definición completa en docs/IMPORT_FORMAT.md §1.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum


class LineType(StrEnum):
    """Qué representa una línea. Determina en qué métricas entra (§1.2 y §1.3)."""

    SALE = "sale"
    CANCELLATION = "cancellation"
    RETURN = "return"
    DISCOUNT = "discount"
    SHIPPING = "shipping"
    FEE = "fee"
    FINANCIAL_ADJUSTMENT = "financial_adjustment"
    INVENTORY_MOVEMENT = "inventory_movement"
    OTHER = "other"


# Campos canónicos que un perfil puede leer de una columna del archivo.
# `country` se divide después en country_code y country_label.
MAPPABLE_FIELDS = frozenset({
    "transaction_date",
    "amount",
    "quantity",
    "unit_price",
    "document_id",
    "external_line_id",
    "customer_ref",
    "product_ref",
    "product_name",
    "country",
    "currency",
    "status",
    "discount_amount",
    "tax_amount",
})


@dataclass(frozen=True, slots=True, kw_only=True)
class CanonicalLine:
    """Una línea de venta normalizada.

    Es una dataclass y no un modelo Pydantic porque los valores ya llegan
    validados por el pipeline, y se crean cientos de miles por importación.
    """

    source_row_number: int
    transaction_date: datetime
    line_type: LineType
    amount: Decimal
    currency: str
    external_line_id: str | None = None
    document_id: str | None = None
    customer_ref: str | None = None
    product_ref: str | None = None
    product_name: str | None = None
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    country_code: str | None = None
    country_label: str | None = None
    status: str | None = None
    discount_amount: Decimal | None = None
    tax_amount: Decimal | None = None
