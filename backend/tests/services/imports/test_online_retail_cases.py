"""Los 16 casos de IMPORT_FORMAT.md §5, de principio a fin.

Cada caso es una fila de sample-data/examples/online_retail_cases.csv. La
cabecera es la fila 1, así que el caso N está en la fila N + 1.
"""

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.imports.canonical import LineType
from app.services.imports.issues import Level
from app.services.imports.pipeline import run_import
from app.services.imports.profiles import load_builtin_profile

ONLINE_RETAIL = load_builtin_profile("online_retail")

CASES_CSV = Path(__file__).resolve().parents[3] / "sample-data" / "examples" / "online_retail_cases.csv"


@pytest.fixture(scope="module")
def result():
    return run_import(CASES_CSV, ONLINE_RETAIL)


def line_for_case(result, case: int):
    row = case + 1
    matches = [line for line in result.lines if line.source_row_number == row]
    assert len(matches) == 1, f"el caso {case} (fila {row}) debería haberse importado"
    return matches[0]


def issues_for_case(result, case: int, level: Level):
    return [i for i in result.issues if i.row == case + 1 and i.level == level]


def warning_codes(result, case: int) -> set[str]:
    return {i.code for i in issues_for_case(result, case, Level.WARNING)}


# --- Caso 1: venta normal ------------------------------------------------

def test_case_1_is_a_sale(result):
    assert line_for_case(result, 1).line_type == LineType.SALE


def test_case_1_amount_is_quantity_times_price(result):
    assert line_for_case(result, 1).amount == Decimal("15.30")


def test_case_1_customer_id_loses_the_trailing_zero_decimal(result):
    assert line_for_case(result, 1).customer_ref == "12345"


def test_case_1_description_loses_the_trailing_space(result):
    assert line_for_case(result, 1).product_name == "WHITE HANGING HEART"


def test_case_1_keeps_document_and_product_references(result):
    line = line_for_case(result, 1)
    assert (line.document_id, line.product_ref) == ("536365", "85123A")


def test_case_1_country_is_normalized_and_original_label_kept(result):
    line = line_for_case(result, 1)
    assert (line.country_code, line.country_label) == ("GB", "United Kingdom")


def test_case_1_currency_comes_from_the_profile(result):
    assert line_for_case(result, 1).currency == "GBP"


def test_case_1_winter_date_in_london_is_the_same_in_utc(result):
    assert line_for_case(result, 1).transaction_date == datetime(2010, 12, 1, 8, 26, tzinfo=timezone.utc)


def test_case_1_has_no_status_and_no_warnings(result):
    assert line_for_case(result, 1).status is None
    assert warning_codes(result, 1) == set()


# --- Casos 2 a 8: tipos de línea ----------------------------------------

def test_case_2_cancellation_subtracts_and_is_marked_cancelled(result):
    line = line_for_case(result, 2)
    assert (line.line_type, line.amount, line.status) == (LineType.CANCELLATION, Decimal("-5.10"), "cancelled")


def test_case_3_postage_is_shipping(result):
    line = line_for_case(result, 3)
    assert (line.line_type, line.amount, line.country_code) == (LineType.SHIPPING, Decimal("54.00"), "FR")


def test_case_4_cancelled_postage_is_still_shipping(result):
    line = line_for_case(result, 4)
    assert (line.line_type, line.amount, line.status) == (LineType.SHIPPING, Decimal("-18.00"), "cancelled")


def test_case_5_discount_subtracts(result):
    line = line_for_case(result, 5)
    assert (line.line_type, line.amount) == (LineType.DISCOUNT, Decimal("-27.50"))


def test_case_6_zero_price_without_customer_is_inventory_movement(result):
    line = line_for_case(result, 6)
    assert (line.line_type, line.customer_ref, line.product_name) == (LineType.INVENTORY_MOVEMENT, None, None)


def test_case_6_amount_is_zero_not_negative_zero(result):
    assert str(line_for_case(result, 6).amount) == "0"


def test_case_7_inventory_note_is_kept_as_product_name(result):
    line = line_for_case(result, 7)
    assert (line.line_type, line.product_name) == (LineType.INVENTORY_MOVEMENT, "damaged")


def test_case_7_summer_date_in_london_is_one_hour_less_in_utc(result):
    assert line_for_case(result, 7).transaction_date == datetime(2011, 6, 14, 9, 37, tzinfo=timezone.utc)


def test_case_8_bad_debt_is_a_financial_adjustment(result):
    line = line_for_case(result, 8)
    assert (line.line_type, line.amount) == (LineType.FINANCIAL_ADJUSTMENT, Decimal("-11062.06"))


# --- Casos 9 a 13: normalización y advertencias -------------------------

def test_case_9_product_code_is_uppercased(result):
    assert line_for_case(result, 9).product_ref == "15056BL"


def test_case_9_eire_becomes_ireland(result):
    line = line_for_case(result, 9)
    assert (line.country_code, line.country_label) == ("IE", "EIRE")


def test_case_10_price_with_three_decimals_keeps_full_precision(result):
    assert line_for_case(result, 10).amount == Decimal("0.001")


def test_case_11_sale_with_zero_price_is_imported_with_a_warning(result):
    line = line_for_case(result, 11)
    assert (line.line_type, line.amount) == (LineType.SALE, Decimal("0"))
    assert "zero_amount_sale" in warning_codes(result, 11)


def test_case_12_channel_islands_has_no_iso_code_but_keeps_the_label(result):
    line = line_for_case(result, 12)
    assert (line.country_code, line.country_label) == (None, "Channel Islands")
    assert warning_codes(result, 12) == {"country_without_code"}


def test_case_13_identical_row_is_imported_and_flagged_as_possible_duplicate(result):
    line_for_case(result, 13)
    duplicates = [i for i in issues_for_case(result, 13, Level.WARNING) if i.code == "possible_duplicate"]
    assert len(duplicates) == 1
    assert "fila 13" in duplicates[0].message


# --- Casos 14 a 16: errores ---------------------------------------------

def test_case_14_customer_id_with_decimals_is_an_error(result):
    errors = issues_for_case(result, 14, Level.ERROR)
    assert [e.field for e in errors] == ["customer_ref"]


def test_case_15_missing_quantity_makes_the_amount_impossible(result):
    errors = issues_for_case(result, 15, Level.ERROR)
    assert [e.field for e in errors] == ["amount"]


def test_case_16_missing_date_is_an_error(result):
    errors = issues_for_case(result, 16, Level.ERROR)
    assert [e.field for e in errors] == ["transaction_date"]


@pytest.mark.parametrize("case", [14, 15, 16])
def test_rows_with_errors_are_not_imported(result, case):
    assert all(line.source_row_number != case + 1 for line in result.lines)


# --- Resumen de la carga -------------------------------------------------

def test_summary_counts_rows(result):
    s = result.summary
    assert (s.rows_read, s.rows_imported, s.rows_with_errors, s.rows_discarded) == (16, 13, 3, 0)


def test_summary_counts_rows_with_warnings(result):
    # Caso 11 (precio 0), 12 (país) y 13 (país y duplicado).
    assert result.summary.rows_with_warnings == 3


def test_summary_counts_lines_by_type(result):
    assert result.summary.line_type_counts == {
        LineType.SALE: 6,
        LineType.CANCELLATION: 1,
        LineType.SHIPPING: 2,
        LineType.DISCOUNT: 1,
        LineType.INVENTORY_MOVEMENT: 2,
        LineType.FINANCIAL_ADJUSTMENT: 1,
    }


def test_summary_counts_lines_without_customer(result):
    assert result.summary.lines_without_customer == 3


def test_summary_counts_uppercased_product_codes(result):
    assert result.summary.product_refs_uppercased == 1


def test_summary_cancellation_with_an_earlier_sale_is_matched(result):
    assert result.summary.cancellations_without_prior_sale == 0


def test_summary_identifies_the_file_by_its_sha256(result):
    assert len(result.summary.file_sha256) == 64


def test_summary_reports_the_currencies_found(result):
    assert result.summary.currencies == ["GBP"]
