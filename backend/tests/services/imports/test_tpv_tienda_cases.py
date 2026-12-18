"""Segundo origen: exportación de un TPV ficticio (InsightFlow.md §17).

Es un archivo muy distinto de Online Retail, importado con el mismo motor y
solo un perfil JSON diferente: cp1252, `;`, una fila de título, cabeceras en
español, fecha y hora separadas, coma decimal y separador de miles, euros con
símbolo, IVA incluido, descuentos por línea, estados, devoluciones con importe
positivo e identificador de línea propio.

La fila 1 es un título y la 2 la cabecera: el primer caso está en la fila 3.
Importes sin IVA redondeados a 4 decimales (D7, D10).
"""

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.imports.canonical import LineStatus, LineType
from app.services.imports.issues import Level
from app.services.imports.pipeline import run_import
from app.services.imports.profiles import load_builtin_profile

CASES_CSV = Path(__file__).resolve().parents[3] / "sample-data" / "examples" / "tpv_tienda_cases.csv"


@pytest.fixture(scope="module")
def result():
    return run_import(CASES_CSV, load_builtin_profile("tpv_tienda"))


def line_at(result, row: int):
    matches = [line for line in result.lines if line.source_row_number == row]
    assert len(matches) == 1, f"la fila {row} debería haberse importado una vez"
    return matches[0]


def issues_at(result, row: int, level: Level):
    return [i for i in result.issues if i.row == row and i.level == level]


# --- Fila 3: venta con descuento e IVA incluido --------------------------

def test_sale_amount_is_after_discount_and_without_vat(result):
    # 2 × 12,40 € = 24,80 € − 1,00 € de descuento = 23,80 € con IVA; /1,21 = 19,6694 €.
    assert line_at(result, 3).amount == Decimal("19.6694")


def test_sale_keeps_the_vat_it_removed(result):
    assert line_at(result, 3).tax_amount == Decimal("4.1306")


def test_sale_keeps_the_line_discount(result):
    assert line_at(result, 3).discount_amount == Decimal("1.00")


def test_date_and_time_columns_are_combined_and_converted_from_madrid(result):
    # Verano en Madrid: UTC+2.
    assert line_at(result, 3).transaction_date == datetime(2025, 6, 14, 8, 37, tzinfo=timezone.utc)


def test_status_is_translated_and_the_original_kept(result):
    line = line_at(result, 3)
    assert (line.status, line.status_label) == (LineStatus.COMPLETED, "Completado")


def test_spanish_country_name_is_found_in_the_catalog(result):
    assert line_at(result, 3).country_code == "ES"


def test_line_identifier_and_text_columns_are_read(result):
    line = line_at(result, 3)
    assert (line.external_line_id, line.document_id, line.customer_ref, line.product_name) == (
        "L001", "T1001", "C-001", "Camiseta básica")


def test_sale_has_no_issues(result):
    assert issues_at(result, 3, Level.WARNING) == []


# --- Filas 4 a 8 --------------------------------------------------------

def test_thousands_separator_and_line_tax_rate(result):
    # 1.234,50 € con IVA del 4 %: 1234,50 / 1,04 = 1187,0192.
    line = line_at(result, 4)
    assert (line.amount, line.tax_amount, line.country_code) == (Decimal("1187.0192"), Decimal("47.4808"), "FR")


def test_empty_discount_is_null(result):
    assert line_at(result, 4).discount_amount is None


def test_return_exported_as_positive_becomes_negative(result):
    line = line_at(result, 5)
    assert (line.line_type, line.quantity, line.amount) == (LineType.RETURN, Decimal("-1"), Decimal("-10.2479"))


def test_return_vat_has_the_same_sign_as_the_amount(result):
    assert line_at(result, 5).tax_amount == Decimal("-2.1521")


def test_empty_tax_rate_uses_the_profile_default(result):
    # Fila 5: «IVA %» vacío -> 21 %.
    assert line_at(result, 5).amount == Decimal("-10.2479")


def test_iso_country_code_is_accepted(result):
    assert line_at(result, 5).country_code == "ES"


def test_cancelled_ticket_is_a_negative_cancellation(result):
    line = line_at(result, 6)
    assert (line.line_type, line.amount, line.customer_ref, line.country_code) == (
        LineType.CANCELLATION, Decimal("-30.7438"), None, "PT")


def test_amount_in_parentheses_is_a_negative_discount_line(result):
    line = line_at(result, 7)
    assert (line.line_type, line.amount, line.tax_amount) == (LineType.DISCOUNT, Decimal("-2.4793"), Decimal("-0.5207"))


def test_pending_order_is_other_with_a_warning(result):
    line = line_at(result, 8)
    assert (line.line_type, line.status, line.product_ref) == (LineType.OTHER, LineStatus.PENDING, "C300")
    warnings = issues_at(result, 8, Level.WARNING)
    assert [i.code for i in warnings] == ["other_line_type"]
    # Con las palabras de la pantalla, no las del perfil por dentro.
    assert warnings[0].message == ("se importa en «Otras», que no cuentan en las ventas "
                                   "(Pedido pendiente de cobro: todavía no es una venta)")


# --- Fila 9: estado desconocido (D12) -----------------------------------

def test_unknown_status_is_an_error(result):
    errors = issues_at(result, 9, Level.ERROR)
    assert [(e.code, e.field) for e in errors] == [("unknown_status", "status")]
    assert errors[0].message == ("el perfil no dice qué significa el estado «En tránsito»; "
                                 "si es un estado nuevo del programa de origen, hay que añadirlo al perfil")


def test_no_message_uses_the_profile_internal_names(result):
    internal = ("status_values", "«other»", "line_type", "classification_rules")
    messages = [i.message for i in result.issues]
    assert [m for m in messages if any(word in m for word in internal)] == []


# --- Filas 10 a 13: identificador de línea (D13) -------------------------

def test_first_copy_of_a_repeated_line_id_is_imported(result):
    assert line_at(result, 10).external_line_id == "L008"


def test_exact_copy_with_the_same_line_id_is_discarded(result):
    assert all(line.source_row_number != 11 for line in result.lines)
    notes = issues_at(result, 11, Level.INFO)
    assert [n.code for n in notes] == ["duplicate_line_id"]
    assert "fila 10" in notes[0].message


@pytest.mark.parametrize("row", [12, 13])
def test_same_line_id_with_different_data_is_an_error_on_every_row(result, row):
    assert [e.code for e in issues_at(result, row, Level.ERROR)] == ["conflicting_line_id"]


# --- Filas 14 a 16: más errores ------------------------------------------

def test_badly_placed_thousands_separator_is_an_error(result):
    assert [e.field for e in issues_at(result, 14, Level.ERROR)] == ["unit_price"]


def test_discount_larger_than_the_amount_is_an_error(result):
    assert [e.field for e in issues_at(result, 15, Level.ERROR)] == ["discount_amount"]


def test_ambiguous_time_at_the_end_of_summer_time_is_an_error(result):
    # 26/10/2025 en Madrid: las 02:30 ocurrieron dos veces.
    assert [e.field for e in issues_at(result, 16, Level.ERROR)] == ["transaction_date"]


# --- Filas 17 y 18: países -----------------------------------------------

def test_spanish_name_of_another_country(result):
    assert line_at(result, 17).country_code == "GB"


def test_unknown_country_is_imported_with_a_warning(result):
    line = line_at(result, 18)
    assert (line.country_code, line.country_label) == (None, "Narnia")
    assert [i.code for i in issues_at(result, 18, Level.WARNING)] == ["country_without_code"]


# --- Resumen -------------------------------------------------------------

def test_summary_counts_rows(result):
    s = result.summary
    assert (s.rows_read, s.rows_imported, s.rows_with_errors, s.rows_discarded) == (16, 9, 6, 1)


def test_summary_separates_discarded_duplicates(result):
    assert (result.summary.rows_empty, result.summary.rows_duplicate_line_id) == (0, 1)


def test_summary_counts_lines_by_type(result):
    assert result.summary.line_type_counts == {
        LineType.SALE: 5,
        LineType.CANCELLATION: 1,
        LineType.RETURN: 1,
        LineType.DISCOUNT: 1,
        LineType.OTHER: 1,
    }


def test_summary_counts_lines_whose_sign_was_changed(result):
    assert result.summary.lines_with_forced_sign == 2


def test_summary_currency(result):
    assert result.summary.currencies == ["EUR"]
