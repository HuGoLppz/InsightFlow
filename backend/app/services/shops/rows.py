"""Un pedido de cualquier tienda como filas de un archivo de InsightFlow (D141).

Cada tienda (woocommerce.py, shopify.py) da sus pedidos con estas filas; desde ahí son una carga
como las demás: se leen con un perfil, se revisan y se pueden revertir. Los importes van sin
impuestos (D10) y con los descuentos ya restados (D11).
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from app.services.imports.canonical import LineStatus, LineType
from app.services.imports.profile import ClassificationRule, ImportProfile

SHIPPING_REF, FEE_REF = "ENVIO", "RECARGO"          # El código de las líneas que no son un producto.
_CENTS = Decimal("0.0001")

FIELDS = ("document_id", "external_line_id", "transaction_date", "status", "currency", "amount",
          "tax_amount", "discount_amount", "quantity", "product_ref", "product_name", "product_category",
          "brand", "customer_ref", "customer_email", "customer_name", "country", "region", "channel",
          "payment_method", "discount_reason")

# Lo que dice la tienda -> si es una venta. «refund» lo ponen las filas de una devolución.
STATUSES = {
    "completed": LineStatus.COMPLETED, "processing": LineStatus.COMPLETED, "refunded": LineStatus.COMPLETED,
    "paid": LineStatus.COMPLETED, "partially_refunded": LineStatus.COMPLETED,
    "pending": LineStatus.PENDING, "on-hold": LineStatus.PENDING, "checkout-draft": LineStatus.PENDING,
    "authorized": LineStatus.PENDING, "partially_paid": LineStatus.PENDING,
    "cancelled": LineStatus.CANCELLED, "failed": LineStatus.CANCELLED, "trash": LineStatus.CANCELLED,
    "voided": LineStatus.CANCELLED, "expired": LineStatus.CANCELLED,
    "refund": LineStatus.RETURNED,
}


def _rule(line_type: LineType, description: str, **when) -> ClassificationRule:
    return ClassificationRule(line_type=line_type, description=description, **when)


PROFILE = ImportProfile(
    name="Conexión con la tienda", source_system="WooCommerce o Shopify, conectada",
    columns={name: name for name in FIELDS}, timezone="UTC", tax_mode="excluded", discount_applied=True,
    status_values=STATUSES,
    classification_rules=(
        _rule(LineType.OTHER, "Pedido anulado: no es una venta", statuses={LineStatus.CANCELLED}),
        _rule(LineType.OTHER, "Pedido sin pagar: todavía no es una venta", statuses={LineStatus.PENDING}),
        _rule(LineType.SHIPPING, "Envío", product_refs={SHIPPING_REF}),
        _rule(LineType.FEE, "Recargo del pedido", product_refs={FEE_REF}),
        _rule(LineType.RETURN, "Devolución", statuses={LineStatus.RETURNED}),
        _rule(LineType.SALE, "Venta", statuses={LineStatus.COMPLETED}),
    ))


@dataclass(slots=True)
class Order:
    """Un pedido tal como está ahora en la tienda."""
    id: str                         # El de la tienda, para no repetirlo en una misma tanda.
    modified: datetime
    shared: dict[str, Any]          # Lo común a sus filas: número, moneda, cliente…
    rows: list[dict[str, Any]] = field(default_factory=list)

    def add(self, line_id: Any, amount: Decimal, tax: Decimal, **more: Any) -> None:
        number = self.shared["document_id"]
        self.rows.append(self.shared | {"external_line_id": f"{number}-{line_id}", "amount": amount,
                                        "tax_amount": tax} | more)


def number(value: Any) -> Decimal:
    """Un importe de la tienda; vacío es cero."""
    if value in (None, ""):
        return Decimal(0)
    try:
        found = Decimal(str(value))
    except InvalidOperation:
        raise ValueError(f"importe {value!r}") from None
    if not found.is_finite():
        raise ValueError(f"importe {value!r}")
    return found


def without_tax(gross: Decimal, total: Decimal, tax: Decimal) -> tuple[Decimal, Decimal]:
    """Un importe suelto, del que solo se sabe el total, repartido como el del pedido entero."""
    share = (gross * tax / total).quantize(_CENTS, ROUND_HALF_UP) if total else Decimal(0)
    return gross - share, share


def write(orders: Iterable[Order], path: Path) -> int:
    """El archivo de la carga. Devuelve cuántos pedidos lleva."""
    count = 0
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, restval="")
        writer.writeheader()
        for order in orders:
            count += 1
            writer.writerows(_texts(order.rows))
    return count


def _texts(rows: list[dict[str, Any]]) -> Iterator[dict[str, str]]:
    for row in rows:
        yield {name: "" if value is None else value.isoformat() if isinstance(value, datetime)
               else f"{value:f}" if isinstance(value, Decimal) else str(value).replace("\0", "")
               for name, value in row.items()}
