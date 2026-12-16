"""Reglas de clasificación del perfil de Online Retail (IMPORT_FORMAT.md §3.3).

Los 16 casos de test_online_retail_cases.py cubren la mayoría de reglas; aquí
están las que esos casos no tocan.
"""

from decimal import Decimal

from app.services.imports.canonical import LineType
from app.services.imports.classification import classify
from app.services.imports.profiles.online_retail import ONLINE_RETAIL

RULES = ONLINE_RETAIL.classification_rules


def classify_line(document_id="536365", product_ref="85123A", quantity="1",
                  unit_price="2.55", customer_ref="12345"):
    return classify(
        RULES,
        document_id=document_id,
        product_ref=product_ref,
        quantity=Decimal(quantity),
        unit_price=Decimal(unit_price),
        customer_ref=customer_ref,
    )


def test_samples_are_other():
    assert classify_line(product_ref="S", quantity="-1", customer_ref=None) == LineType.OTHER


def test_gift_vouchers_are_other():
    assert classify_line(product_ref="GIFT_0001_20", unit_price="16.67") == LineType.OTHER


def test_gift_voucher_rule_ignores_letter_case():
    assert classify_line(product_ref="gift_0001_20", unit_price="16.67") == LineType.OTHER


def test_manual_lines_are_financial_adjustments():
    assert classify_line(product_ref="M", quantity="-1", unit_price="50") == LineType.FINANCIAL_ADJUSTMENT


def test_lowercase_manual_code_is_also_a_financial_adjustment():
    assert classify_line(product_ref="m") == LineType.FINANCIAL_ADJUSTMENT


def test_carriage_is_shipping():
    assert classify_line(product_ref="C2", unit_price="50") == LineType.SHIPPING


def test_amazon_fee_is_a_fee():
    assert classify_line(product_ref="AMAZONFEE", quantity="-1", unit_price="100") == LineType.FEE


def test_code_rules_take_precedence_over_cancellation_prefix():
    # Una comisión anulada sigue siendo una comisión.
    assert classify_line(document_id="C540000", product_ref="AMAZONFEE",
                         quantity="-1", unit_price="100") == LineType.FEE


def test_zero_price_without_customer_and_positive_quantity_is_inventory_movement():
    # Notas como "found": stock que aparece, sin valor comercial.
    assert classify_line(quantity="10", unit_price="0", customer_ref=None) == LineType.INVENTORY_MOVEMENT


def test_sale_without_customer_is_still_a_sale():
    assert classify_line(customer_ref=None) == LineType.SALE


def test_line_that_matches_no_rule_returns_none():
    # Sin prefijo, cantidad negativa, precio positivo y con cliente:
    # el archivo real no tiene ninguna, y si aparece hay que revisarla.
    assert classify_line(quantity="-3", unit_price="2.55") is None
