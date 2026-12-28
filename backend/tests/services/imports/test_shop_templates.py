"""Las plantillas de Shopify, WooCommerce y PrestaShop (mejora 20, D97).

Los archivos de tests/fixtures son inventados, con las cabeceras de la documentación
de cada programa. Los importes esperados están calculados a mano:

Shopify (ventas 2×10 + (30−5) + 3×8 + 10 = 79): descuento del pedido −4; reembolsos 8 + 10
= 18, porque los 16 del #1005, devuelto entero, incluyen 6 de envío; netas 79 − 4 − 18 = 57;
envíos 6 + 5 = 11, sin los 6 devueltos; anulado 10 y pendiente 30
en «Otras»; 3 pedidos y 2 + 1 + 3 + 1 = 7 unidades.

WooCommerce: 100 + 40 + 60 − 60 = 140; pedidos 3; unidades 3 + 1 + 2 = 6.

PrestaShop (IVA 21 %): 121/1,21 + 60,50/1,21 = 100 + 50 = 150; pedidos 2.
"""

from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.services.imports.canonical import LineType
from app.services.imports.inspection import inspect_file
from app.services.imports.pipeline import run_import
from app.services.imports.profile import ImportProfile
from app.services.imports.profiles import load_builtin_profile

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
SHOPIFY = FIXTURES / "shopify_pedidos.csv"
WOO = FIXTURES / "woocommerce_pedidos.csv"
PRESTA = FIXTURES / "prestashop_pedidos.csv"
NET = (LineType.SALE, LineType.CANCELLATION, LineType.RETURN, LineType.DISCOUNT)


def adapted(path: Path, key: str, **changes) -> ImportProfile:
    """La plantilla tal como la propone la inspección del archivo, con lo que se pregunta."""
    found = next(t for t in inspect_file(path).templates if t.key == key)
    assert found.fits, found.missing_columns
    return ImportProfile.model_validate({**found.definition.model_dump(mode="json"), **changes})


def amounts(result, currency="EUR"):
    return result.summary.amount_by_currency[currency]


def net(result):
    return sum((amounts(result).get(t, Decimal(0)) for t in NET), Decimal(0))


def orders(result):
    return {l.document_id for l in result.lines if l.line_type == LineType.SALE}


def units(result):
    return sum(l.quantity or 0 for l in result.lines if l.line_type == LineType.SALE)


def test_shopify_figures_match_the_hand_calculation():
    result = run_import(SHOPIFY, adapted(SHOPIFY, "shopify"))

    assert result.issues_with_level("error") == []
    assert amounts(result) == {
        LineType.SALE: Decimal("79.00"), LineType.DISCOUNT: Decimal("-4.00"),
        LineType.RETURN: Decimal("-18.00"), LineType.SHIPPING: Decimal("11.00"),
        LineType.OTHER: Decimal("40.00")}
    assert net(result) == Decimal("57.00")
    assert orders(result) == {"#1001", "#1002", "#1005"}
    assert units(result) == 7
    assert (result.summary.rows_read, result.summary.rows_imported) == (6, 6)


def test_shopify_completes_the_order_data_downwards_only_inside_the_order():
    result = run_import(SHOPIFY, adapted(SHOPIFY, "shopify"))

    first, second = [l for l in result.lines if l.document_id == "#1001"
                     and l.line_type == LineType.SALE]
    assert second.transaction_date == first.transaction_date
    assert (second.customer_ref, second.country_code, second.channel, second.currency) == (
        "ana@example.com", "ES", "web", "EUR")
    # La marca es de cada artículo; el correo, del pedido (D105 y D107).
    assert (first.brand, second.brand) == ("Marca Uno", "Marca Dos")
    assert second.customer_email == "ana@example.com"
    assert second.amount == Decimal("25.00")        # 30 − 5 de descuento de la línea.


def test_shopify_order_amounts_are_one_line_each_with_the_order_date():
    result = run_import(SHOPIFY, adapted(SHOPIFY, "shopify"))

    extra = [(l.document_id, l.line_type, l.amount, l.row_part) for l in result.lines if l.row_part]
    assert extra == [
        ("#1001", LineType.DISCOUNT, Decimal("-4.00"), 1),
        ("#1001", LineType.SHIPPING, Decimal("6.00"), 2),
        ("#1002", LineType.SHIPPING, Decimal("5.00"), 2),
        ("#1002", LineType.RETURN, Decimal("-8.00"), 3),
        # Devuelto entero: 16 menos los 6 del envío, que tampoco cuenta ya como cobrado.
        ("#1005", LineType.RETURN, Decimal("-10.00"), 3)]
    assert all(l.quantity is None and l.product_ref is None for l in result.lines if l.row_part)


def test_shopify_says_the_amounts_of_orders_that_do_not_count():
    result = run_import(SHOPIFY, adapted(SHOPIFY, "shopify"))

    note = next(i for i in result.issues if i.code == "order_amounts_not_counted")
    assert "2 pedidos" in note.message


HEADER = "Name,Financial Status,Currency,Created at,Lineitem quantity,Lineitem price,Discount Amount\n"
MINIMAL = {
    "name": "Prueba", "timezone": "Europe/Madrid", "status_values": {"paid": "completed"},
    "columns": {"document_id": "Name", "status": "Financial Status", "currency": "Currency",
                "transaction_date": "Created at", "quantity": "Lineitem quantity",
                "unit_price": "Lineitem price", "order_discount": "Discount Amount"},
    "fill_down": ["transaction_date", "status", "currency"],
    "classification_rules": [{"line_type": "sale", "description": "Venta",
                              "statuses": ["completed"]}]}


def run_text(tmp_path, rows: str, **changes):
    path = tmp_path / "p.csv"
    path.write_text(HEADER + rows, encoding="utf-8")
    return run_import(path, ImportProfile.model_validate({**MINIMAL, **changes}))


def test_data_is_never_completed_from_one_order_to_another(tmp_path):
    result = run_text(tmp_path, "#1,paid,EUR,2026-03-02,1,10,0\n#2,,,,1,10,0\n")

    assert [l.document_id for l in result.lines] == ["#1"]
    assert [i.field for i in result.issues_with_level("error")] == ["transaction_date", "currency"]


def test_an_order_amount_repeated_on_every_row_counts_once(tmp_path):
    result = run_text(tmp_path, "#1,paid,EUR,2026-03-02,1,10,2\n#1,,,,1,10,2\n")

    assert [l.amount for l in result.lines if l.row_part] == [Decimal("-2")]
    assert result.issues_with_level("warning") == []


def test_a_different_second_order_amount_is_said_with_its_figure(tmp_path):
    result = run_text(tmp_path, "#1,paid,EUR,2026-03-02,1,10,2\n#1,,,,1,10,3\n")

    assert [l.amount for l in result.lines if l.row_part] == [Decimal("-2")]
    warning, = result.issues_with_level("warning")
    assert (warning.code, warning.row) == ("order_amount_ignored", 3)
    assert "3" in warning.message


def test_if_the_first_row_fails_the_order_amount_goes_with_the_next_one(tmp_path):
    result = run_text(tmp_path, "#1,paid,EUR,2026-03-02,uno,10,2\n#1,,,,1,10,\n")

    assert [(l.line_type, l.source_row_number) for l in result.lines] == [
        (LineType.SALE, 3), (LineType.DISCOUNT, 3)]


def test_if_no_row_of_the_order_is_imported_the_amount_is_said(tmp_path):
    result = run_text(tmp_path, "#1,paid,EUR,2026-03-02,uno,10,2.50\n")

    warning, = result.issues_with_level("warning")
    assert warning.code == "order_amount_lost"
    assert "2.50" in warning.message


def test_an_order_amount_that_is_not_a_number_is_said(tmp_path):
    result = run_text(tmp_path, "#1,paid,EUR,2026-03-02,1,10,gratis\n")

    warning, = result.issues_with_level("warning")
    assert (warning.code, warning.field) == ("order_amount_lost", "order_discount")
    assert "gratis" in warning.message


@pytest.mark.parametrize("field", ["quantity", "unit_price", "order_discount", "document_id"])
def test_amounts_and_quantities_are_never_completed_downwards(field):
    with pytest.raises(ValidationError):
        ImportProfile.model_validate({**MINIMAL, "fill_down": [field]})


def test_order_data_needs_the_order_number():
    columns = {k: v for k, v in MINIMAL["columns"].items() if k != "document_id"}
    with pytest.raises(ValidationError):
        ImportProfile.model_validate({**MINIMAL, "columns": columns})


def test_saved_profiles_without_the_new_options_are_still_valid():
    saved = load_builtin_profile("tpv_tienda").model_dump(mode="json")
    del saved["fill_down"]

    assert ImportProfile.model_validate(saved).fill_down == ()


def test_woocommerce_figures():
    result = run_import(WOO, adapted(WOO, "woocommerce", currency="EUR"))

    assert result.issues_with_level("error") == []
    assert net(result) == Decimal("140.00")
    assert orders(result) == {"2001", "2002", "2003"}
    assert units(result) == 6
    assert amounts(result)[LineType.OTHER] == Decimal("40.00")     # Anulado y pendiente.
    assert all(l.product_ref is None and l.product_name is None for l in result.lines)


def test_the_payment_method_comes_from_the_column_of_each_shop():
    woo = run_import(WOO, adapted(WOO, "woocommerce", currency="EUR"))
    presta = run_import(PRESTA, adapted(PRESTA, "prestashop", currency="EUR"))

    assert "Card" in {l.payment_method for l in woo.lines}
    assert "Card" in {l.payment_method for l in presta.lines}
    # El tipo que quita el total de PrestaShop es el del perfil (D101).
    assert {l.tax_rate for l in presta.lines} == {Decimal(21)}


def test_prestashop_figures_without_the_tax():
    result = run_import(PRESTA, adapted(PRESTA, "prestashop", currency="EUR"))

    assert result.issues_with_level("error") == []
    assert net(result) == Decimal("150.0000")
    assert orders(result) == {"10", "11"}
    assert {l.country_code for l in result.lines} == {"ES", "FR", "PT"}
    assert sum(l.tax_amount for l in result.lines if l.line_type == LineType.SALE) == Decimal("31.50")


@pytest.mark.parametrize("path, key", [(SHOPIFY, "shopify"), (WOO, "woocommerce"),
                                       (PRESTA, "prestashop")])
def test_each_file_fits_only_its_own_shop_template(path, key):
    fitting = [t.key for t in inspect_file(path).templates if t.fits]

    assert fitting == [key]


def test_optional_columns_that_are_missing_are_left_out():
    columns = next(t for t in inspect_file(SHOPIFY).templates if t.key == "shopify").definition.columns

    assert columns["channel"] == "Source"
    assert "store" not in columns and "seller" not in columns
    assert columns["brand"] == "Vendor"             # Es la marca, no quien vende.
    assert "payment_method" not in columns          # Este archivo no la trae.


def test_what_cannot_be_read_from_the_file_is_asked():
    by_key = {t.key: t for t in inspect_file(PRESTA).templates}
    questions = by_key["prestashop"].questions

    assert questions.currency and questions.tax_rate
    assert not questions.decimal_separator and not questions.date_formats
    assert questions.statuses == []
    definition = by_key["prestashop"].definition
    assert (definition.csv_delimiter, definition.decimal_separator, definition.date_format) == (
        ";", ",", "%d/%m/%Y %H:%M:%S")


def test_an_ambiguous_date_is_asked_and_never_guessed(tmp_path):
    path = tmp_path / "p.csv"
    path.write_text("ID;Reference;Total;Status;Date\n1;AAAA;10,00;Frozen;02/03/2026\n", encoding="utf-8")

    found = next(t for t in inspect_file(path).templates if t.key == "prestashop")

    assert found.fits
    assert found.questions.date_formats == ["%d/%m/%Y", "%m/%d/%Y"]
    assert found.questions.statuses == ["Frozen"]


# --- El cupón (D123) ---------------------------------------------------------------

def test_the_shopify_code_reaches_every_line_of_its_order(tmp_path):
    header, first, *rest = SHOPIFY.read_text(encoding="utf-8").splitlines()
    path = tmp_path / "shopify.csv"
    path.write_text("\n".join([header + ",Discount Code", first + ",VERANO10",
                                *(row + "," for row in rest)]) + "\n", encoding="utf-8")
    result = run_import(path, adapted(path, "shopify"))

    # Shopify lo escribe solo en la primera fila; el descuento del pedido va en su propia línea.
    assert {(l.document_id, l.discount_reason) for l in result.lines} == {
        ("#1001", "VERANO10"), *((f"#100{n}", None) for n in range(2, 6))}
    assert [l.discount_reason for l in result.lines if l.line_type == LineType.DISCOUNT] == ["VERANO10"]


def test_the_woocommerce_coupons_are_read(tmp_path):
    path = tmp_path / "woo.csv"
    path.write_text(WOO.read_text(encoding="utf-8").replace('Manta",3,,', 'Manta",3,"VERANO10, ENVIO",'),
                    encoding="utf-8")
    result = run_import(path, adapted(path, "woocommerce"))
    assert [(l.document_id, l.discount_reason) for l in result.lines if l.discount_reason] == [
        ("2001", "VERANO10, ENVIO")]
