"""Lectura del archivo de origen: columnas ausentes, filas vacías y cancelaciones."""

import zipfile
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest

from app.services.imports import source
from app.services.imports.canonical import LineType
from app.services.imports.pipeline import SourceFormatError, run_import
from app.services.imports.profile import ImportProfile
from app.services.imports.profiles import load_builtin_profile

ONLINE_RETAIL = load_builtin_profile("online_retail")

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
    [issue] = [i for i in result.issues if i.row == 2]
    assert issue.code == "unclassified_line"
    assert issue.message == ("la línea no encaja en ninguna regla del perfil: "
                             "se importa en «Otras», que no cuentan en las ventas")


# --- Opciones del perfil para otros orígenes -----------------------------

def simple_profile(**overrides):
    data = {
        "name": "Prueba",
        "columns": {"transaction_date": "Fecha", "document_id": "Doc", "product_ref": "Ref",
                    "quantity": "Uds", "unit_price": "Precio"},
        "currency": "EUR",
        "timezone": "Europe/Madrid",
        "classification_rules": [{"line_type": "sale", "description": "Venta"}],
    }
    data.update(overrides)
    return ImportProfile(**data)


def write_text(tmp_path: Path, text: str, encoding: str = "utf-8") -> Path:
    path = tmp_path / "datos.csv"
    path.write_text(text, encoding=encoding)
    return path


def test_wrong_encoding_stops_the_import_with_a_hint(tmp_path):
    path = write_text(tmp_path, "Fecha,Doc,Ref,Uds,Precio\n2025-06-14,T1,Camión,1,5\n", encoding="cp1252")
    with pytest.raises(SourceFormatError, match="codificación"):
        run_import(path, simple_profile())


def test_a_first_row_longer_than_the_header_stops_the_import_instead_of_shifting_values(tmp_path):
    # pandas tomaba los campos de más como índice y desplazaba los valores sin avisar:
    # «Precio» habría recibido el 7 y «Uds», el 5.
    path = write_text(tmp_path, "Fecha,Doc,Ref,Uds,Precio\n2025-06-14,T1,A,5,9.95,7\n")
    with pytest.raises(SourceFormatError, match="la primera línea de datos tiene 6 campos y la cabecera, 5"):
        run_import(path, simple_profile())


def test_a_later_row_longer_than_the_header_stops_the_import_with_its_line(tmp_path):
    path = write_text(tmp_path, ("Fecha,Doc,Ref,Uds,Precio\n2025-06-14,T1,A,5,9.95\n"
                                 "2025-06-14,T2,A,5,9.95,7\n"))
    with pytest.raises(SourceFormatError, match="la línea 3 tiene 6 campos y la cabecera, 5"):
        run_import(path, simple_profile())


def test_configurable_duplicate_key(tmp_path):
    path = write_text(tmp_path, (
        "Fecha,Doc,Ref,Uds,Precio\n"
        "2025-06-14 10:00,T1,A,1,5\n"
        "2025-06-14 10:00,T1,A,2,5\n"     # misma clave documento + producto
        "2025-06-14 10:00,T1,B,1,5\n"
    ))
    result = run_import(path, simple_profile(duplicate_key=("document_id", "product_ref")))
    assert [(i.row, i.code) for i in result.issues if i.level == "warning"] == [(3, "possible_duplicate")]


def test_empty_time_keeps_the_date_at_midnight_with_a_warning(tmp_path):
    path = write_text(tmp_path, "Fecha,Hora,Doc,Ref,Uds,Precio\n2025-06-14,,T1,A,1,5\n")
    profile = simple_profile(columns={"transaction_date": "Fecha", "transaction_time": "Hora", "document_id": "Doc",
                                      "product_ref": "Ref", "quantity": "Uds", "unit_price": "Precio"})
    result = run_import(path, profile)
    assert result.lines[0].transaction_date.isoformat() == "2025-06-13T22:00:00+00:00"
    assert [i.code for i in result.issues if i.row == 2] == ["missing_time"]


def test_tax_excluded_with_rate_computes_the_tax(tmp_path):
    path = write_text(tmp_path, "Fecha,Doc,Ref,Uds,Precio\n2025-06-14 10:00,T1,A,2,10\n")
    result = run_import(path, simple_profile(tax_mode="excluded", default_tax_rate="21"))
    assert (result.lines[0].amount, result.lines[0].tax_amount) == (Decimal("20"), Decimal("4.2000"))


def test_tax_included_with_a_tax_column_subtracts_it(tmp_path):
    path = write_text(tmp_path, "Fecha,Doc,Ref,Uds,Precio,IVA\n2025-06-14 10:00,T1,A,1,12.10,2.10\n")
    profile = simple_profile(tax_mode="included",
                             columns={"transaction_date": "Fecha", "document_id": "Doc", "product_ref": "Ref",
                                      "quantity": "Uds", "unit_price": "Precio", "tax_amount": "IVA"})
    result = run_import(path, profile)
    assert (result.lines[0].amount, result.lines[0].tax_amount) == (Decimal("10.00"), Decimal("2.10"))


def test_discount_per_unit_is_multiplied_by_the_quantity(tmp_path):
    path = write_text(tmp_path, "Fecha,Doc,Ref,Uds,Precio,Dto\n2025-06-14 10:00,T1,A,3,10,1\n")
    profile = simple_profile(discount_applied=False, discount_basis="unit",
                             columns={"transaction_date": "Fecha", "document_id": "Doc", "product_ref": "Ref",
                                      "quantity": "Uds", "unit_price": "Precio", "discount_amount": "Dto"})
    result = run_import(path, profile)
    assert (result.lines[0].amount, result.lines[0].discount_amount) == (Decimal("27"), Decimal("3"))


def test_discount_already_applied_does_not_change_the_amount(tmp_path):
    path = write_text(tmp_path, "Fecha,Doc,Ref,Uds,Precio,Dto\n2025-06-14 10:00,T1,A,3,10,4\n")
    profile = simple_profile(discount_applied=True,
                             columns={"transaction_date": "Fecha", "document_id": "Doc", "product_ref": "Ref",
                                      "quantity": "Uds", "unit_price": "Precio", "discount_amount": "Dto"})
    result = run_import(path, profile)
    assert (result.lines[0].amount, result.lines[0].discount_amount) == (Decimal("30"), Decimal("4"))


def test_excel_with_title_row_serial_dates_and_time_fractions(tmp_path):
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["Informe de ventas"])
    sheet.append(["Fecha", "Hora", "Doc", "Ref", "Uds", "Precio"])
    sheet.append([45822, 0.5, "T1", "A", 2, 9.95])     # 14/06/2025 a las 12:00
    path = tmp_path / "ventas.xlsx"
    workbook.save(path)

    profile = simple_profile(skip_rows=1, numeric_dates="excel_serial",
                             columns={"transaction_date": "Fecha", "transaction_time": "Hora", "document_id": "Doc",
                                      "product_ref": "Ref", "quantity": "Uds", "unit_price": "Precio"})
    result = run_import(path, profile)
    line = result.lines[0]
    assert (line.source_row_number, line.transaction_date.isoformat(), line.amount) == (
        3, "2025-06-14T10:00:00+00:00", Decimal("19.90"))


def test_amounts_by_line_type_are_kept_apart_per_currency(tmp_path):
    # D24: nunca se suman importes de monedas distintas, tampoco en el resumen.
    profile = ImportProfile(
        name="Varias monedas", timezone="Europe/Madrid", date_format="%Y-%m-%d",
        columns={"transaction_date": "Fecha", "amount": "Importe", "currency": "Moneda"},
        classification_rules=[{"line_type": "sale", "description": "Venta", "amount_sign": "positive"},
                              {"line_type": "return", "description": "Devolución", "amount_sign": "negative"}])
    path = write_csv(tmp_path, "2025-01-01,10.00,EUR\n2025-01-02,7.50,USD\n2025-01-03,5.00,EUR\n"
                               "2025-01-04,-2.00,EUR\n", header="Fecha,Importe,Moneda\n")
    summary = run_import(path, profile).summary
    assert summary.amount_by_currency == {
        "EUR": {LineType.SALE: Decimal("15.00"), LineType.RETURN: Decimal("-2.00")},
        "USD": {LineType.SALE: Decimal("7.50")},
    }


# --- Una celda imposible de guardar es un error de su fila (D17) ------------------------

@pytest.mark.parametrize("row, field", [
    ("2025-06-15,T2,R,8412345678905,2", "quantity"),       # Un código de barras como cantidad.
    ("2025-06-15,T2,R,1,1e30", "unit_price"),
    ("2025-06-15,T2,R,1,1e999999", "unit_price"),
    ("2025-06-15,T2,R,99999999999,99999999", "amount"),    # Caben por separado; el producto, no.
    ("2025-06-15,T\x002,R,1,2", "document_id"),
    ("0001-01-01,T2,R,1,2", "transaction_date"),
])
def test_a_cell_that_cannot_be_stored_only_rejects_its_row(tmp_path, row, field):
    path = write_csv(tmp_path, f"2025-06-14,T1,R,1,2\n{row}\n", header="Fecha,Doc,Ref,Uds,Precio\n")
    result = run_import(path, simple_profile())

    assert (result.summary.rows_imported, result.summary.rows_with_errors) == (1, 1)
    [error] = [i for i in result.issues if i.level == "error"]
    assert (error.row, error.field) == (3, field)


def test_the_largest_values_that_fit_are_accepted(tmp_path):
    path = write_csv(tmp_path, "2025-06-14,T1,R,99999999999.999,1\n2025-06-14,T2,R,1,99999999999999.9999\n",
                     header="Fecha,Doc,Ref,Uds,Precio\n")
    assert run_import(path, simple_profile()).summary.rows_imported == 2


def test_an_infinite_number_in_excel_only_rejects_its_row(tmp_path):
    path = tmp_path / "datos.xlsx"
    book = openpyxl.Workbook()
    for values in (["Fecha", "Doc", "Ref", "Uds", "Precio"], ["2025-06-14", "T1", "R", 1, 2],
                   ["2025-06-14", "T2", "R", 1, 12345]):
        book.active.append(values)
    book.save(path)
    rewrite_part(path, "xl/worksheets/sheet1.xml", lambda xml: xml.replace(b"12345", b"1E400"))

    summary = run_import(path, simple_profile()).summary
    assert (summary.rows_imported, summary.rows_with_errors) == (1, 1)


# --- Un Excel que se expande al abrirlo -------------------------------------------------

def rewrite_part(path: Path, name: str, change) -> None:
    with zipfile.ZipFile(path) as book:
        parts = {info.filename: book.read(info) for info in book.infolist()}
    parts[name] = change(parts.get(name, b""))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as book:
        for part, content in parts.items():
            book.writestr(part, content)


@pytest.fixture
def workbook(tmp_path) -> Path:
    path = tmp_path / "datos.xlsx"
    book = openpyxl.Workbook()
    book.active.append(["Fecha", "Doc", "Ref", "Uds", "Precio"])
    book.active.append(["2025-06-14", "T1", "R", 1, 2])
    book.save(path)
    return path


@pytest.mark.parametrize("part, limit", [("xl/worksheets/sheet1.xml", "MAX_SHEET_BYTES"),
                                         ("xl/sharedStrings.xml", "MAX_OTHER_PARTS_BYTES")])
def test_an_excel_too_big_once_decompressed_is_not_opened(workbook, monkeypatch, part, limit):
    monkeypatch.setattr(source, limit, 50_000)
    rewrite_part(workbook, part, lambda xml: xml + b" " * 60_000)
    monkeypatch.setattr(openpyxl, "load_workbook", lambda *a, **k: pytest.fail("no debe abrirlo"))

    with pytest.raises(SourceFormatError, match="demasiado grande"):
        run_import(workbook, simple_profile())


def test_an_excel_compressed_beyond_what_is_normal_is_not_opened(workbook):
    # 12 MB de espacios caben en unos KB: ningún programa de hojas de cálculo lo produce.
    rewrite_part(workbook, "xl/worksheets/sheet1.xml", lambda xml: xml + b" " * (12 * 1024 * 1024))

    with pytest.raises(SourceFormatError, match="comprimido"):
        run_import(workbook, simple_profile())


def test_a_row_number_beyond_what_excel_allows_does_not_fill_the_gap(workbook):
    # openpyxl devuelve una fila vacía por cada una que falta hasta la 2.000.000.000.
    rewrite_part(workbook, "xl/worksheets/sheet1.xml",
                 lambda xml: xml.replace(b'<row r="2"', b'<row r="2000000000"'))

    with pytest.raises(SourceFormatError, match="1.048.576 filas"):
        run_import(workbook, simple_profile())
