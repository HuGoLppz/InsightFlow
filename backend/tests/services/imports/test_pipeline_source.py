"""Lectura del archivo de origen: columnas ausentes, filas vacías y cancelaciones."""

from pathlib import Path

import pytest

from app.services.imports.pipeline import SourceFormatError, run_import
from app.services.imports.profiles.online_retail import ONLINE_RETAIL

HEADER = "InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n"


def write_csv(tmp_path: Path, body: str, header: str = HEADER) -> Path:
    path = tmp_path / "datos.csv"
    path.write_text(header + body, encoding="utf-8")
    return path


def test_missing_mapped_column_stops_the_import_before_reading_rows(tmp_path):
    header_without_customer = "InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,Country\n"
    path = write_csv(tmp_path, "536365,85123A,X,6,2010-12-01 08:26:00,2.55,France\n", header_without_customer)
    with pytest.raises(SourceFormatError, match="CustomerID"):
        run_import(path, ONLINE_RETAIL)


def test_completely_empty_rows_are_discarded_not_reported_as_errors(tmp_path):
    path = write_csv(tmp_path, (
        "536365,85123A,X,6,2010-12-01 08:26:00,2.55,12345,France\n"
        ",,,,,,,\n"
    ))
    result = run_import(path, ONLINE_RETAIL)
    s = result.summary
    assert (s.rows_read, s.rows_imported, s.rows_with_errors, s.rows_discarded) == (2, 1, 0, 1)


def test_cancellation_without_an_earlier_sale_is_counted(tmp_path):
    path = write_csv(tmp_path, (
        "C536379,85123A,X,-2,2010-12-01 09:41:00,2.55,12345,France\n"
        "536400,85123A,X,2,2010-12-02 10:00:00,2.55,12345,France\n"
    ))
    result = run_import(path, ONLINE_RETAIL)
    assert result.summary.cancellations_without_prior_sale == 1


def test_unknown_country_has_no_code_and_a_warning(tmp_path):
    path = write_csv(tmp_path, "536365,85123A,X,6,2010-12-01 08:26:00,2.55,12345,Atlantis\n")
    result = run_import(path, ONLINE_RETAIL)
    assert result.lines[0].country_code is None
    assert [i.code for i in result.issues if i.row == 2] == ["country_without_code"]


def test_line_matching_no_rule_is_imported_as_other_with_a_warning(tmp_path):
    path = write_csv(tmp_path, "536365,85123A,X,-3,2010-12-01 08:26:00,2.55,12345,France\n")
    result = run_import(path, ONLINE_RETAIL)
    assert result.lines[0].line_type == "other"
    assert [i.code for i in result.issues if i.row == 2] == ["unclassified_line"]
