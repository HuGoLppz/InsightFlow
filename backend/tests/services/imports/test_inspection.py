"""Leer un archivo sin importarlo, para el asistente (tarea 1 del asistente, T36).

La inspección no guarda nada: dice cómo se ha leído el archivo (formato, hojas,
codificación, separador, filas antes de la cabecera), sus columnas, unas filas de
muestra, los valores de las columnas con pocos valores distintos y qué perfiles
de la empresa encajan con él.
"""

import uuid
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

from app.services.imports.inspection import (ProfileCandidate, ReadingChoices, inspect_file)
from app.services.imports.profiles import load_builtin_profile
from app.services.imports.source import SourceFormatError

EXAMPLES = Path(__file__).resolve().parents[3] / "sample-data" / "examples"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"
ONLINE_RETAIL_CASES = EXAMPLES / "online_retail_cases.csv"

TPV_COLUMNS = ["Id línea", "Ticket", "Fecha", "Hora", "Código", "Artículo", "Unidades", "PVP",
               "Descuento", "IVA %", "Estado", "Cliente", "País"]


def candidate(key: str, **changes) -> ProfileCandidate:
    profile = load_builtin_profile(key)
    if changes:
        profile = profile.model_copy(update=changes)
    return ProfileCandidate(id=uuid.uuid4(), name=profile.name, profile=profile)


def write_csv(tmp_path: Path, text: str, encoding: str = "utf-8") -> Path:
    path = tmp_path / "datos.csv"
    path.write_text(text, encoding=encoding)
    return path


def write_xlsx(tmp_path: Path, sheets: dict[str, list[list]]) -> Path:
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    path = tmp_path / "datos.xlsx"
    book.save(path)
    return path


# --- CSV: lo que se detecta -----------------------------------------------------

def test_a_csv_is_read_with_the_detected_encoding_separator_and_title_rows():
    # El TPV de ejemplo: cp1252, punto y coma y una fila de título antes de la cabecera.
    result = inspect_file(TPV_CASES)

    assert result.format == "csv"
    assert result.sheets == []
    assert (result.reading.encoding, result.reading.csv_delimiter, result.reading.skip_rows) == (
        "cp1252", ";", 1)
    assert result.columns == TPV_COLUMNS
    assert result.sample_rows[0] == ["L001", "T1001", "14/06/2025", "10:37", "A100", "Camiseta básica",
                                     "2", "12,40 €", "1,00", "21", "Completado", "C-001", "España"]


def test_a_utf8_csv_with_commas_and_no_title_is_detected_as_such():
    result = inspect_file(ONLINE_RETAIL_CASES)

    assert (result.reading.encoding, result.reading.csv_delimiter, result.reading.skip_rows) == (
        "utf-8", ",", 0)
    assert result.columns[:3] == ["InvoiceNo", "StockCode", "Description"]


def test_what_the_user_chooses_wins_over_what_is_detected():
    result = inspect_file(TPV_CASES, ReadingChoices(skip_rows=0))

    assert (result.reading.encoding, result.reading.csv_delimiter, result.reading.skip_rows) == (
        "cp1252", ";", 0)
    assert result.columns[0] == "Exportación TPV - Tienda Centro (datos ficticios)"   # El título.


def test_a_header_with_some_empty_names_is_not_taken_for_a_title(tmp_path):
    path = write_csv(tmp_path, "Fecha,Importe,,Cliente\n2025-01-01,10,x,C1\n2025-01-02,12,y,C2\n")

    result = inspect_file(path)

    assert result.reading.skip_rows == 0
    assert result.columns == ["Fecha", "Importe", "Unnamed: 2", "Cliente"]


def test_a_title_row_with_a_single_field_is_detected(tmp_path):
    path = write_csv(tmp_path, "Ventas de enero\nFecha;Importe;Cliente\n01/01/2025;10,5;C1\n")

    result = inspect_file(path)

    assert (result.reading.csv_delimiter, result.reading.skip_rows) == (";", 1)
    assert result.columns == ["Fecha", "Importe", "Cliente"]


def test_rows_longer_than_the_header_are_explained_not_a_crash(tmp_path):
    # Con el título tomado por cabecera, las filas tienen más campos que ella.
    path = write_csv(tmp_path, "Ventas de enero\nFecha;Importe;Cliente\n01/01/2025;10,5;C1\n")

    with pytest.raises(SourceFormatError, match="la primera línea de datos tiene 3 campos y la cabecera, 1"):
        inspect_file(path, ReadingChoices(skip_rows=0))


def test_empty_cells_come_as_none(tmp_path):
    path = write_csv(tmp_path, "Fecha,Importe,Cliente\n2025-01-01,10,\n")

    assert inspect_file(path).sample_rows == [["2025-01-01", "10", None]]


def test_a_given_encoding_that_does_not_fit_is_explained(tmp_path):
    path = write_csv(tmp_path, "Fecha,Artículo\n2025-01-01,Camión\n", encoding="cp1252")

    with pytest.raises(SourceFormatError, match="codificación «utf-8»"):
        inspect_file(path, ReadingChoices(encoding="utf-8"))


def test_an_encoding_that_cannot_be_recognised_must_be_chosen(tmp_path):
    path = tmp_path / "datos.csv"
    path.write_bytes(b"Fecha,Importe\n2025-01-01,\x81\x8d\x8f\n")    # Ni UTF-8 ni cp1252.

    with pytest.raises(SourceFormatError, match="indica la codificación"):
        inspect_file(path)


def test_an_empty_file_is_explained(tmp_path):
    path = write_csv(tmp_path, "")

    with pytest.raises(SourceFormatError, match="vacío"):
        inspect_file(path)


# --- Muestra y valores distintos --------------------------------------------------

def test_the_sample_has_at_most_twenty_rows(tmp_path):
    path = write_csv(tmp_path, "Fecha,Importe\n" + "".join(f"2025-01-01,{n}\n" for n in range(30)))

    result = inspect_file(path)

    assert len(result.sample_rows) == 20
    assert (result.rows_scanned, result.scan_complete) == (30, True)


def test_only_the_first_rows_are_scanned(tmp_path):
    path = write_csv(tmp_path, "Fecha,Importe\n" + "".join(f"2025-01-01,{n}\n" for n in range(30)))

    result = inspect_file(path, scan_rows=10)

    assert (result.rows_scanned, result.scan_complete) == (10, False)


def test_columns_with_few_values_list_them_to_translate_states():
    result = inspect_file(TPV_CASES)

    assert result.distinct_values["Estado"] == ["Anulado", "Completado", "Devuelto", "En tránsito",
                                                "Pendiente"]
    assert result.distinct_values["Fecha"] is not None


def test_columns_with_many_values_do_not_list_them(tmp_path):
    path = write_csv(tmp_path, "Importe,Moneda\n" + "".join(f"{n},EUR\n" for n in range(25)))

    result = inspect_file(path)

    assert result.distinct_values == {"Importe": None, "Moneda": ["EUR"]}


# --- Excel ---------------------------------------------------------------------

def test_an_excel_lists_its_sheets_and_reads_the_first_by_default(tmp_path):
    path = write_xlsx(tmp_path, {
        "Ventas": [["Fecha", "Unidades", "Precio"], [datetime(2010, 12, 1, 8, 26), 6, 2.55]],
        "Notas": [["Texto"], ["hola"]],
    })

    result = inspect_file(path)

    assert result.format == "xlsx"
    assert result.sheets == ["Ventas", "Notas"]
    assert result.reading.sheet_name == "Ventas"
    assert (result.reading.encoding, result.reading.csv_delimiter) == (None, None)
    assert result.columns == ["Fecha", "Unidades", "Precio"]
    assert result.sample_rows == [["2010-12-01 08:26:00", "6", "2.55"]]


def test_an_excel_sheet_can_be_chosen(tmp_path):
    path = write_xlsx(tmp_path, {"Ventas": [["Fecha"]], "Notas": [["Texto"], ["hola"]]})

    result = inspect_file(path, ReadingChoices(sheet_name="Notas"))

    assert (result.reading.sheet_name, result.columns, result.sample_rows) == ("Notas", ["Texto"],
                                                                              [["hola"]])


def test_an_excel_title_row_is_detected(tmp_path):
    path = write_xlsx(tmp_path, {"Hoja": [["Informe de ventas"], ["Fecha", "Doc", "Importe"],
                                          [45822, "T1", 9.95]]})

    result = inspect_file(path)

    assert result.reading.skip_rows == 1
    assert result.columns == ["Fecha", "Doc", "Importe"]


def test_a_missing_sheet_names_the_ones_there_are(tmp_path):
    path = write_xlsx(tmp_path, {"Ventas": [["Fecha"]]})

    with pytest.raises(SourceFormatError, match="«Ventas»"):
        inspect_file(path, ReadingChoices(sheet_name="Enero"))


def test_a_file_that_is_not_really_an_excel_is_explained(tmp_path):
    path = tmp_path / "datos.xlsx"
    path.write_text("Fecha,Importe\n", encoding="utf-8")

    with pytest.raises(SourceFormatError, match="Excel"):
        inspect_file(path)


# --- Perfiles que encajan --------------------------------------------------------

def test_each_profile_is_checked_with_its_own_reading_options():
    tpv = candidate("tpv_tienda")

    # La inspección toma el título por cabecera; el perfil del TPV se lo salta.
    result = inspect_file(TPV_CASES, ReadingChoices(skip_rows=0), profiles=[tpv])

    fit = result.profiles[0]
    assert (fit.id, fit.name, fit.missing_columns, fit.problem) == (tpv.id, tpv.name, [], None)


def test_a_profile_that_does_not_fit_lists_the_columns_it_misses():
    tpv, retail = candidate("tpv_tienda"), candidate("online_retail")

    result = inspect_file(ONLINE_RETAIL_CASES, profiles=[tpv, retail])

    fits = {fit.id: fit for fit in result.profiles}
    assert fits[retail.id].missing_columns == []
    assert fits[tpv.id].missing_columns == list(tpv.profile.columns.values())
    assert fits[tpv.id].problem is None


def test_a_profile_that_cannot_even_read_the_file_says_why(tmp_path):
    path = write_xlsx(tmp_path, {"Ventas": [["Fecha"]]})
    other_sheet = candidate("online_retail", sheet_name="Enero")

    result = inspect_file(path, profiles=[other_sheet])

    assert result.profiles[0].missing_columns == []
    assert "«Enero»" in result.profiles[0].problem


def test_a_profile_in_another_encoding_says_so():
    # Online Retail se lee en UTF-8; el CSV del TPV está en cp1252.
    result = inspect_file(TPV_CASES, profiles=[candidate("online_retail")])

    assert "codificación «utf-8»" in result.profiles[0].problem


def test_a_csv_profile_does_not_fit_an_excel_with_a_message_not_an_error(tmp_path):
    path = write_xlsx(tmp_path, {"Ventas": [["InvoiceNo"]]})

    result = inspect_file(path, profiles=[candidate("online_retail")])

    assert "InvoiceDate" in result.profiles[0].missing_columns
