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


class LineStatus(StrEnum):
    """Estado normalizado. Cada perfil traduce a estos valores los de su origen."""

    COMPLETED = "completed"
    PENDING = "pending"
    CANCELLED = "cancelled"
    RETURNED = "returned"
    REFUNDED = "refunded"


# Campos canónicos que un perfil puede leer de una columna del archivo.
# `country` se divide después en country_code y country_label; `status` en
# status y status_label. `transaction_time` solo se usa para calcular transaction_date.
MAPPABLE_FIELDS = frozenset({
    "transaction_date",
    "transaction_time",
    "tax_rate",
    "amount",
    "quantity",
    "unit_price",
    "document_id",
    "external_line_id",
    "customer_ref",
    "product_ref",
    "product_name",
    "product_category",
    "country",
    "region",
    "currency",
    "status",
    "discount_amount",
    "tax_amount",
    "cost_amount",
    "store",
    "channel",
    "seller",
    "supplier",
    "brand",
    "payment_method",
    "discount_reason",
    "product_model",
    "product_size",
    "product_color",
    "customer_email",
    "customer_name",
    "cancelled_at",
    "order_discount",
    "order_shipping",
    "order_refund",
})

# Importes del pedido entero (D97): cada uno es una línea propia, con su número de parte
# (`row_part`) dentro de la fila del archivo y su tipo.
ORDER_AMOUNTS: tuple[tuple[str, int, LineType], ...] = (
    ("order_discount", 1, LineType.DISCOUNT),
    ("order_shipping", 2, LineType.SHIPPING),
    ("order_refund", 3, LineType.RETURN),
)

# Lo que se puede completar hacia abajo dentro de un pedido (D97): nunca importes ni cantidades.
FILLABLE_FIELDS = frozenset({
    "transaction_date", "transaction_time", "currency", "status", "cancelled_at", "customer_ref",
    "country", "region", "store", "channel", "seller", "payment_method", "discount_reason",
    "customer_email",
    "customer_name",
})


@dataclass(frozen=True, slots=True, kw_only=True)
class CanonicalLine:
    """Una línea de venta normalizada.

    Es una dataclass y no un modelo Pydantic porque los valores ya llegan
    validados por el pipeline, y se crean cientos de miles por importación.
    """

    source_row_number: int
    row_part: int = 0       # 0: la fila; 1 a 3: un importe de su pedido (ORDER_AMOUNTS, D97).
    transaction_date: datetime
    line_type: LineType
    amount: Decimal          # Sin impuestos (D10) y después de descuentos (D11), con signo.
    currency: str
    external_line_id: str | None = None
    document_id: str | None = None
    customer_ref: str | None = None
    product_ref: str | None = None
    product_name: str | None = None
    product_category: str | None = None   # Tal como venía: los análisis lo agrupan (D55).
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    country_code: str | None = None
    country_label: str | None = None
    region: str | None = None             # Tal como venía, dentro de su país (D56).
    status: LineStatus | None = None
    status_label: str | None = None
    discount_amount: Decimal | None = None   # Descuento total de la línea, siempre positivo (D11).
    tax_amount: Decimal | None = None        # Mismo signo que amount: amount + tax_amount = importe con impuestos.
    # Coste total de la línea, sin impuestos y con su signo: margen = amount - cost_amount (D79).
    cost_amount: Decimal | None = None
    # Dónde, por qué canal y quién vendió, tal como venía: los análisis lo agrupan (D80).
    store: str | None = None
    channel: str | None = None
    seller: str | None = None
    # De quién se compra el producto y de qué marca es (D105), y cómo se pagó (D106).
    supplier: str | None = None
    brand: str | None = None
    payment_method: str | None = None
    # El cupón o la promoción (D123), y qué variante de un modelo es el producto (D124).
    discount_reason: str | None = None
    product_model: str | None = None
    product_size: str | None = None
    product_color: str | None = None
    # El porcentaje que dice el archivo o el perfil (21 = 21 %); nunca se deduce (D101).
    tax_rate: Decimal | None = None
    # Dato personal (D107): no sale en listas, búsquedas, incidencias ni registros.
    customer_email: str | None = None
    customer_name: str | None = None      # Dato personal también (D142).
