"""Reglas de clasificación del perfil de Online Retail (IMPORT_FORMAT.md §3.3).

Los 16 casos de test_online_retail_cases.py cubren la mayoría de reglas; aquí
están las que esos casos no tocan.
"""

from decimal import Decimal

from app.services.imports.canonical import LineStatus, LineType
from app.services.imports.classification import classify, find_rule
from app.services.imports.profile import ClassificationRule
from app.services.imports.profiles import load_builtin_profile

ONLINE_RETAIL = load_builtin_profile("online_retail")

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


# --- Condiciones por estado y por signo del importe (carencias 1 y 2) ----

def make_rule(**conditions):
    return ClassificationRule(line_type=LineType.RETURN, description="Devolución", **conditions)


def test_rule_can_require_a_status():
    rule = make_rule(statuses=frozenset({LineStatus.RETURNED}))
    assert rule.matches(document_id="T1", product_ref="A", quantity=Decimal(1),
                        unit_price=Decimal(5), customer_ref=None, status=LineStatus.RETURNED)
    assert not rule.matches(document_id="T1", product_ref="A", quantity=Decimal(1),
                            unit_price=Decimal(5), customer_ref=None, status=LineStatus.COMPLETED)


def test_rule_with_status_condition_does_not_match_lines_without_status():
    rule = make_rule(statuses=frozenset({LineStatus.RETURNED}))
    assert not rule.matches(document_id="T1", product_ref="A", quantity=Decimal(1),
                            unit_price=Decimal(5), customer_ref=None)


def test_rule_can_require_the_sign_of_the_amount():
    rule = make_rule(amount_sign="negative")
    assert rule.matches(document_id="T1", product_ref=None, quantity=None, unit_price=None,
                        customer_ref=None, amount=Decimal("-10"))
    assert not rule.matches(document_id="T1", product_ref=None, quantity=None, unit_price=None,
                            customer_ref=None, amount=Decimal("10"))


def test_find_rule_returns_the_rule_with_its_sign_action():
    rules = (make_rule(statuses=frozenset({LineStatus.RETURNED}), force_sign="negative"),)
    rule = find_rule(rules, document_id="T1", product_ref="A", quantity=Decimal(1),
                     unit_price=Decimal(5), customer_ref=None, status=LineStatus.RETURNED)
    assert rule.force_sign == "negative"
