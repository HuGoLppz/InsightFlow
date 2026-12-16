"""Clasificación de líneas según las reglas de un perfil (IMPORT_FORMAT.md §3.3)."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from app.services.imports.canonical import LineStatus, LineType
from app.services.imports.profile import ClassificationRule


def find_rule(
    rules: Iterable[ClassificationRule],
    *,
    document_id: str | None,
    product_ref: str | None,
    quantity: Decimal | None,
    unit_price: Decimal | None,
    customer_ref: str | None,
    status: LineStatus | None = None,
    amount: Decimal | None = None,
) -> ClassificationRule | None:
    """Primera regla que se cumple, en el orden del perfil. None si ninguna."""
    for rule in rules:
        if rule.matches(document_id=document_id, product_ref=product_ref, quantity=quantity,
                        unit_price=unit_price, customer_ref=customer_ref, status=status, amount=amount):
            return rule
    return None


def classify(rules: Iterable[ClassificationRule], **line) -> LineType | None:
    rule = find_rule(rules, **line)
    return rule.line_type if rule else None
