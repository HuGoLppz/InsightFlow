"""Lectura del archivo de origen: columnas ausentes, filas vacías y cancelaciones."""

import zipfile
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest

from app.services.imports import source
from app.services.imports.canonical import LineType
from app.services.imports.inspection import inspect_file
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


# --- Un identificador de línea que se repite mucho ---------------------------------------

def test_a_line_id_repeated_all_over_the_file_does_not_list_every_row_in_every_message(tmp_path):
    # Un número de línea que empieza de nuevo en cada pedido: con la lista entera en cada fila,
    # los mensajes de un archivo de 189 KB ocupaban 94 MB.
    rows = "".join(f"2025-06-14,T{n // 4},{n % 4 + 1},{n + 1}\n" for n in range(4_000))
    path = write_csv(tmp_path, rows, header="Fecha,Doc,Linea,Importe\n")
    profile = simple_profile(columns={"transaction_date": "Fecha", "document_id": "Doc",
                                      "external_line_id": "Linea", "amount": "Importe"})
    errors = [i for i in run_import(path, profile).issues if i.code == "conflicting_line_id"]

    assert len(errors) == 4_000
    assert errors[0].message == ("el identificador de línea «1» aparece en las filas 2, 6, 10, 14, 18 "
                                 "y 995 más con datos distintos")
    assert max(len(i.message) for i in errors) < 200


@pytest.mark.parametrize("times, listed", [(5, "2, 3, 4, 5, 6"), (6, "2, 3, 4, 5, 6 y 1 más")])
def test_a_line_id_repeated_a_few_times_accounts_for_all_its_rows(tmp_path, times, listed):
    rows = "".join(f"2025-06-14,T{n},L1,{n + 1}\n" for n in range(times))
    path = write_csv(tmp_path, rows, header="Fecha,Doc,Linea,Importe\n")
    profile = simple_profile(columns={"transaction_date": "Fecha", "document_id": "Doc",
                                      "external_line_id": "Linea", "amount": "Importe"})
    assert {i.message for i in run_import(path, profile).issues if i.code == "conflicting_line_id"} == {
        f"el identificador de línea «L1» aparece en las filas {listed} con datos distintos"}


def test_a_thousands_point_the_profile_does_not_expect_rejects_the_row_instead_of_dividing_by_1000(tmp_path):
    path = write_csv(tmp_path, '2025-06-14,T1,R,1.000,"2,50"\n2025-06-14,T2,R,3,"2,50"\n',
                     header="Fecha,Doc,Ref,Uds,Precio\n")
    result = run_import(path, simple_profile(decimal_separator=","))

    assert [(line.source_row_number, line.amount) for line in result.lines] == [(3, Decimal("7.50"))]
    [error] = [i for i in result.issues if i.level == "error"]
    assert (error.row, error.field) == (2, "quantity")


# --- Un Excel dañado ------------------------------------------------------------------------

@pytest.mark.parametrize("part, change", [
    ("xl/workbook.xml", lambda xml: xml[:40]),
    ("[Content_Types].xml", lambda xml: xml[:40]),
    ("[Content_Types].xml", lambda xml: xml.replace(b"sheet.main+xml", b"otra+xml")),   # Un ZIP que no es un libro.
    ("xl/styles.xml", lambda xml: xml[:40]),
    ("xl/worksheets/sheet1.xml", lambda xml: xml[:-60]),
    ("xl/worksheets/sheet1.xml", lambda xml: xml.replace(b"<v>1</v>", b"<v>uno</v>")),
])
def test_a_damaged_excel_is_explained_and_the_file_is_released(workbook, part, change):
    rewrite_part(workbook, part, change)

    with pytest.raises(SourceFormatError, match="está dañado"):
        run_import(workbook, simple_profile())
    with pytest.raises(SourceFormatError, match="está dañado"):
        inspect_file(workbook)
    # En Windows, un archivo que se queda abierto no se puede borrar: el del cliente seguiría
    # en la carpeta temporal.
    workbook.unlink()


# --- Líneas en blanco en un CSV: el número de fila es el que se ve en una hoja de cálculo ------

BAD_ROW = "2025-06-14,T9,R,1,no-es-un-precio\n"


def error_rows(path, **profile):
    result = run_import(path, simple_profile(**profile))
    return [i.row for i in result.issues if i.level == "error"], result.summary


@pytest.mark.parametrize("before, row, empty", [
    ("2025-06-14,T1,R,1,2\n\n", 4, 1),
    ("\n\n2025-06-14,T1,R,1,2\n", 5, 2),
    ("2025-06-14,T1,R,1,2\n   \n", 4, 1),
    ("2025-06-14,T1,R,1,2\n,,,,\n\n", 5, 2),
])
def test_blank_lines_count_for_the_row_number_and_are_discarded(tmp_path, before, row, empty):
    path = write_csv(tmp_path, before + BAD_ROW, header="Fecha,Doc,Ref,Uds,Precio\n")
    rows, summary = error_rows(path)
    assert (rows, summary.rows_empty, summary.rows_imported) == ([row], empty, 1)


@pytest.mark.parametrize("title, skip_rows", [("\n\n", 0), ("Informe\n\n", 1), ("Informe\n\n", 2)])
def test_blank_lines_before_the_header_count_too(tmp_path, title, skip_rows):
    path = write_csv(tmp_path, "2025-06-14,T1,R,1,2\n" + BAD_ROW,
                     header=title + "Fecha,Doc,Ref,Uds,Precio\n")
    assert error_rows(path, skip_rows=skip_rows)[0] == [5]


def test_the_row_after_a_text_of_several_lines_is_the_one_a_spreadsheet_shows(tmp_path):
    # Entre comillas, un salto de línea es parte de la celda: para una hoja de cálculo es una fila.
    path = write_csv(tmp_path, '2025-06-14,T1,"camisa\nroja",1,2\n' + BAD_ROW,
                     header="Fecha,Doc,Ref,Uds,Precio\n")
    assert error_rows(path)[0] == [3]


@pytest.mark.parametrize("end", ["\n", "\n\n\n", "\r\n  \r\n"])
def test_blank_lines_at_the_end_do_not_count(tmp_path, end):
    # Como en Excel, donde las filas vacías del final tampoco cuentan.
    path = write_csv(tmp_path, "2025-06-14,T1,R,1,2" + end, header="Fecha,Doc,Ref,Uds,Precio\n")
    summary = run_import(path, simple_profile()).summary
    assert (summary.rows_read, summary.rows_empty) == (1, 0)


def test_a_repeated_line_id_names_the_right_rows_after_a_blank_line(tmp_path):
    path = write_csv(tmp_path, "2025-06-14,T1,L1,5\n\n2025-06-14,T2,L1,7\n",
                     header="Fecha,Doc,Linea,Importe\n")
    profile = simple_profile(columns={"transaction_date": "Fecha", "document_id": "Doc",
                                      "external_line_id": "Linea", "amount": "Importe"})
    errors = [i for i in run_import(path, profile).issues if i.level == "error"]
    assert [i.row for i in errors] == [2, 4]
    assert "aparece en las filas 2, 4 " in errors[0].message


def test_doubled_line_ends_are_not_blank_lines(tmp_path):
    # «\\r\\r\\n»: lo escriben los programas que convierten dos veces los saltos de línea.
    path = tmp_path / "datos.csv"
    path.write_bytes(b"Fecha,Doc,Ref,Uds,Precio\r\r\n2025-06-14,T1,R,1,2\r\r\n,,,,\r\r\n"
                     + BAD_ROW.encode().replace(b"\n", b"\r\r\n") + b",,,,\r\r\n")
    rows, summary = error_rows(path)
    assert (rows, summary.rows_read, summary.rows_empty) == ([4], 4, 2)


@pytest.mark.parametrize("delimiter", [";", "\t"])
def test_a_row_of_only_delimiters_at_the_end_counts_as_an_empty_row(tmp_path, delimiter):
    text = "Fecha;Doc;Importe\n2025-06-14;T1;5\n;;\n;;\n\n".replace(";", delimiter)
    result = run_import(write_text(tmp_path, text), simple_profile(csv_delimiter=delimiter, columns={
        "transaction_date": "Fecha", "document_id": "Doc", "amount": "Importe"}))

    assert (result.summary.rows_read, result.summary.rows_empty) == (3, 2)


# --- Cabeceras numéricas, saltos de línea antiguos y prefijos de pedido ----------------

def test_an_excel_with_numeric_headers_is_read_by_the_names_the_wizard_shows(tmp_path):
    path = tmp_path / "datos.xlsx"
    book = openpyxl.Workbook()
    for row in (["Fecha", 2024, "2024", 1.5], ["2025-06-14", 10, 20, 30]):
        book.active.append(row)
    book.save(path)

    columns = inspect_file(path).columns
    result = run_import(path, simple_profile(columns={
        "transaction_date": "Fecha", "amount": "2024", "discount_amount": "1.5"},
        discount_applied=True))

    assert columns == ["Fecha", "2024", "2024.1", "1.5"]
    assert [(line.amount, line.discount_amount) for line in result.lines] == [
        (Decimal(10), Decimal(30))]


@pytest.mark.parametrize("title", ["", "Ventas de enero\r"])
def test_a_csv_with_old_mac_line_ends_is_inspected_and_imported(tmp_path, title):
    path = tmp_path / "datos.csv"
    path.write_bytes(f"{title}Fecha,Importe\r2025-06-14,10\r2025-06-15,20\r".encode())

    found = inspect_file(path)
    result = run_import(path, simple_profile(
        skip_rows=found.reading.skip_rows,
        columns={"transaction_date": "Fecha", "amount": "Importe"}))

    assert found.columns == ["Fecha", "Importe"]
    assert (found.reading.skip_rows, found.rows_scanned) == (1 if title else 0, 2)
    assert [line.amount for line in result.lines] == [Decimal(10), Decimal(20)]


@pytest.mark.parametrize("prefixes", [{"DEV": "returned", "D": "pending"},
                                      {"D": "pending", "dev": "returned"}])
def test_the_longest_document_prefix_wins_whatever_their_order(tmp_path, prefixes):
    # PostgreSQL guarda las claves de un JSON de más corta a más larga: el orden no se conserva.
    path = write_csv(tmp_path, "2025-06-14,DEV1,5\n2025-06-14,D2,5\n", header="Fecha,Doc,Importe\n")
    lines = run_import(path, simple_profile(
        columns={"transaction_date": "Fecha", "document_id": "Doc", "amount": "Importe"},
        document_status_prefixes=prefixes)).lines

    assert [line.status for line in lines] == ["returned", "pending"]
