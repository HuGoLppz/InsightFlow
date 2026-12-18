"""Prueba de aceptación de la Etapa 1 sobre el archivo Online Retail completo.

Las cifras se contrastan con docs/inspection/online_retail.md, que se obtuvo
de forma independiente con Pandas. El archivo no está en Git: si no existe,
la prueba se omite. Tarda unos 30 segundos, por eso se ejecuta aparte:

    pytest -m dataset
"""

from decimal import Decimal
from pathlib import Path

import pytest

from app.services.imports.canonical import LineType
from app.services.imports.issues import Level
from app.services.imports.pipeline import run_import
from app.services.imports.profiles import load_builtin_profile

ONLINE_RETAIL = load_builtin_profile("online_retail")

DATASET = Path(__file__).resolve().parents[3] / "sample-data" / "raw" / "Online Retail.xlsx"
EXPECTED_SHA256 = "43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d"

pytestmark = [
    pytest.mark.dataset,
    pytest.mark.skipif(not DATASET.exists(), reason=f"no se encuentra {DATASET}"),
]


@pytest.fixture(scope="module")
def result():
    return run_import(DATASET, ONLINE_RETAIL)


def warnings_with_code(result, code: str) -> int:
    return sum(1 for i in result.issues_with_level(Level.WARNING) if i.code == code)


def test_it_is_the_expected_file(result):
    assert result.summary.file_sha256 == EXPECTED_SHA256


def test_every_row_is_read_and_imported_without_errors(result):
    s = result.summary
    assert (s.rows_read, s.rows_imported, s.rows_with_errors, s.rows_discarded) == (541_909, 541_909, 0, 0)


def test_special_codes_match_the_inspection(result):
    counts = result.summary.line_type_counts
    # Inspección §5: POST 1.256 + DOT 710 + C2 144; AMAZONFEE 34 + BANK CHARGES 37 + CRUK 16;
    # D 77; A 3 + M 571 + m 1; S 63 + vales 34.
    assert counts[LineType.SHIPPING] == 2_110
    assert counts[LineType.FEE] == 87
    assert counts[LineType.DISCOUNT] == 77
    assert counts[LineType.FINANCIAL_ADJUSTMENT] == 575
    assert counts[LineType.OTHER] == 97


def test_remaining_line_types(result):
    # Primeras cifras obtenidas con las reglas aprobadas; no salen de la inspección.
    counts = result.summary.line_type_counts
    assert counts[LineType.SALE] == 527_795
    assert counts[LineType.CANCELLATION] == 8_704
    assert counts[LineType.INVENTORY_MOVEMENT] == 2_464


def test_net_total_matches_the_inspection(result):
    # Inspección §12: Σ Quantity × UnitPrice = 9.747.747,93 (calculado con float).
    assert list(result.summary.amount_by_currency) == ["GBP"]
    total = sum(result.summary.amount_by_currency["GBP"].values(), Decimal(0))
    assert total.quantize(Decimal("0.01")) == Decimal("9747747.93")


def test_inventory_movements_have_no_monetary_effect(result):
    assert result.summary.amount_by_currency["GBP"][LineType.INVENTORY_MOVEMENT] == 0


def test_exact_duplicates_match_the_inspection(result):
    assert warnings_with_code(result, "possible_duplicate") == 5_268


def test_countries_without_iso_code_match_the_inspection(result):
    # Channel Islands 758 + Unspecified 446 + European Community 61.
    assert warnings_with_code(result, "country_without_code") == 1_265


def test_no_line_falls_outside_the_classification_rules(result):
    assert warnings_with_code(result, "unclassified_line") == 0


def test_lines_without_customer_match_the_inspection(result):
    assert result.summary.lines_without_customer == 135_080


def test_period_is_converted_to_utc(result):
    s = result.summary
    assert (s.first_transaction.isoformat(), s.last_transaction.isoformat()) == (
        "2010-12-01T08:26:00+00:00", "2011-12-09T12:50:00+00:00")
