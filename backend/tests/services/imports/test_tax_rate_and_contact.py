"""Proveedor, marca, forma de pago, tipo de impuesto y correo del cliente al importar
(D101, D105, D106 y D107).

El archivo de ejemplo es inventado; sus cifras están calculadas a mano en cada test.
"""

from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.services.imports.canonical import LineType
from app.services.imports.issues import Level
from app.services.imports.pipeline import run_import
from app.services.imports.profile import ImportProfile, load_profile

BACKEND = Path(__file__).resolve().parents[3]
CASES_CSV = BACKEND / "sample-data" / "examples" / "tienda_impuestos_cases.csv"
CASES_PROFILE = BACKEND / "tests" / "fixtures" / "tienda_impuestos_profile.json"
RULES = [{"line_type": "sale", "description": "Venta"}]


def imported(tmp_path, header: str, *rows: str, columns: dict[str, str], **options):
    path = tmp_path / "ventas.csv"
    path.write_text("\n".join([f"Fecha,Importe,{header}", *(f"2026-03-01,{r}" for r in rows)])
                    + "\n", encoding="utf-8")
    values = {"name": "P", "timezone": "Europe/Madrid", "currency": "EUR",
              "columns": {"transaction_date": "Fecha", "amount": "Importe"} | columns,
              "classification_rules": RULES}
    return run_import(path, ImportProfile(**values | options))


def test_the_sample_file_keeps_each_value_as_it_came():
    result = run_import(CASES_CSV, load_profile(CASES_PROFILE))

    assert [(l.supplier, l.brand, l.payment_method) for l in result.lines] == [
        ("Loza SL", "Arena", "Tarjeta"),
        ("Infusiones SA", None, "Tarjeta"),         # La forma de pago, de la primera fila.
        ("LOZA  SL", "Arena", "Efectivo"), (None, None, "Bizum"), (None, None, None)]
    # 100 × 21 % = 21; 20 × 10 % = 2; −10 × 21 % = −2,10; sin tipo; 5 × 0 % = 0.
    assert [(l.tax_rate, l.tax_amount) for l in result.lines] == [
        (Decimal(21), Decimal("21")), (Decimal(10), Decimal("2")),
        (Decimal(21), Decimal("-2.10")), (None, None), (Decimal(0), Decimal(0))]
    assert [l.customer_email for l in result.lines] == [
        "ana@example.com", "ana@example.com", "ana.nueva@example.com", None, None]


# --- El tipo de impuesto (D101) -----------------------------------------------------

RATE, TAX = {"tax_rate": "Tipo"}, {"tax_amount": "Cuota"}


def rates(result) -> list[Decimal | None]:
    return [line.tax_rate for line in result.lines]


@pytest.mark.parametrize("mode", ["included", "excluded"])
def test_the_rate_of_the_file_goes_before_the_one_of_the_profile(tmp_path, mode):
    result = imported(tmp_path, "Tipo", "121,21", "110,10", "121,", columns=RATE, tax_mode=mode,
                      default_tax_rate="5.2")

    assert rates(result) == [Decimal("21"), Decimal("10"), Decimal("5.2")]


def test_a_rate_is_never_worked_out_from_the_amount_of_the_tax(tmp_path):
    # 21 de 100 parece un 21 %, pero el archivo no lo dice. El del perfil tampoco se ha usado.
    result = imported(tmp_path, "Cuota", "100,21", columns=TAX, tax_mode="excluded",
                      default_tax_rate="10")

    assert (result.lines[0].tax_amount, result.lines[0].tax_rate) == (Decimal(21), None)


def test_with_both_columns_each_one_is_kept(tmp_path):
    result = imported(tmp_path, "Cuota,Tipo", "100,21,21", columns=RATE | TAX, tax_mode="excluded")

    assert (result.lines[0].tax_amount, result.lines[0].tax_rate) == (Decimal(21), Decimal(21))


def test_without_knowing_whether_the_tax_is_included_no_rate_is_kept(tmp_path):
    result = imported(tmp_path, "Otra", "100,x", columns={}, tax_mode="unknown",
                      default_tax_rate="21")

    assert (result.lines[0].tax_amount, result.lines[0].tax_rate) == (None, None)


def test_the_rate_is_kept_with_four_decimals(tmp_path):
    result = imported(tmp_path, "Tipo", "100,8.87515", columns=RATE, tax_mode="excluded")

    assert rates(result) == [Decimal("8.8752")]


# --- El correo (D107) ---------------------------------------------------------------

CONTACT = {"customer_ref": "Cliente", "customer_email": "Correo"}


def test_the_email_is_kept_in_lower_case_without_spaces(tmp_path):
    result = imported(tmp_path, "Cliente,Correo", "10,C1,  ANA.Lopez+web@Tienda.Example.COM ",
                      "10,C2,", columns=CONTACT)

    assert [l.customer_email for l in result.lines] == ["ana.lopez+web@tienda.example.com", None]
    assert result.issues_with_level(Level.WARNING) == []


@pytest.mark.parametrize("wrong", [
    "ana", "ana@", "@example.com", "ana@example", "ana lopez@example.com", "ana@@example.com",
    "ana@example..com", "ana..b@example.com", "ana.@example.com", "=ana@example.com",
    "ana@example.com; luis@example.com", "ana@-example.com", "Ana <ana@example.com>",
    "a" * 65 + "@example.com", "ana@" + "a.b" * 90 + ".com", "ana@example.c0m", "12"])
def test_a_wrong_email_is_a_warning_that_does_not_repeat_it(tmp_path, wrong):
    result = imported(tmp_path, "Cliente,Correo", f'10,C1,"{wrong}"', columns=CONTACT)

    assert [(l.amount, l.customer_email) for l in result.lines] == [(Decimal(10), None)]
    warning, = result.issues_with_level(Level.WARNING)
    assert (warning.code, warning.field, warning.row) == ("invalid_email", "customer_email", 2)
    assert wrong not in warning.message
    assert "sin correo" in warning.message


def test_an_email_that_cannot_be_read_is_not_an_error_either(tmp_path):
    result = imported(tmp_path, "Cliente,Correo", "10,C1,ana\0@example.com", columns=CONTACT)

    assert [i.code for i in result.issues] == ["invalid_email", "tax_mode_unknown"]


def test_the_email_needs_to_know_whose_it_is():
    with pytest.raises(ValidationError, match="customer_ref"):
        ImportProfile(name="P", timezone="Europe/Madrid", currency="EUR", columns={
            "transaction_date": "Fecha", "amount": "Importe", "customer_email": "Correo"})


# --- Pedidos con los datos solo en la primera fila (D97) --------------------------------

def test_the_lines_of_the_whole_order_carry_its_payment_its_email_and_its_rate(tmp_path):
    result = imported(
        tmp_path, "Pedido,Cliente,Correo,Pago,Marca,Envio", "10,1,C1,ana@example.com,Tarjeta,X,5",
        columns=CONTACT | {"document_id": "Pedido", "payment_method": "Pago", "brand": "Marca",
                           "order_shipping": "Envio"},
        tax_mode="excluded", default_tax_rate="21")

    sale, shipping = result.lines
    assert shipping.line_type == LineType.SHIPPING
    assert (shipping.payment_method, shipping.customer_email, shipping.tax_rate) == (
        "Tarjeta", "ana@example.com", Decimal(21))
    assert (sale.brand, shipping.brand) == ("X", None)      # No es de ningún producto.


@pytest.mark.parametrize("field", ["supplier", "brand", "tax_rate"])
def test_what_belongs_to_a_product_is_never_completed_downwards(field):
    with pytest.raises(ValidationError, match="fill_down"):
        ImportProfile(name="P", timezone="Europe/Madrid", currency="EUR", tax_mode="excluded",
                      fill_down=(field,), columns={"transaction_date": "F", "amount": "I",
                                                   "document_id": "P", field: "X"})


# --- El nombre del cliente (D142) -------------------------------------------------------

def test_the_name_is_kept_as_it_comes_next_to_the_code(tmp_path):
    result = imported(tmp_path, "Cliente,Nombre", "10,C1, Ana Ruiz ", "10,C2,",
                      columns={"customer_ref": "Cliente", "customer_name": "Nombre"})

    assert [(line.customer_ref, line.customer_name) for line in result.lines] == [("C1", "Ana Ruiz"), ("C2", None)]


def test_the_name_needs_to_know_whose_it_is():
    with pytest.raises(ValidationError, match="customer_ref"):
        ImportProfile(name="P", timezone="Europe/Madrid", currency="EUR", columns={
            "transaction_date": "Fecha", "amount": "Importe", "customer_name": "Nombre"})
