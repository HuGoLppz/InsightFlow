"""Importación por bloques (etapa E, tarea E3).

El importador lee el archivo fila a fila y entrega las líneas en bloques, sin
tener el archivo entero en memoria. El resultado tiene que ser idéntico al de
leerlo de una vez:

- Excel se lee con openpyxl en modo de solo lectura, imitando lo que hacía
  pandas.read_excel (tipos de celda, textos que significan «vacío», filas cortas,
  filas vacías al final, nombres de columna repetidos).
- El tamaño del bloque no cambia nada del resultado.
"""

import csv
import dataclasses
import math
from datetime import datetime
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from app.services.imports.pipeline import (ImportResult, TooManyRows, run_import,
                                           stream_import)
from app.services.imports.profiles import load_builtin_profile
from app.services.imports.source import open_source

EXAMPLES = Path(__file__).resolve().parents[3] / "sample-data" / "examples"
TPV = load_builtin_profile("tpv_tienda")
ONLINE_RETAIL = load_builtin_profile("online_retail")


def normalized(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    return value


def pandas_rows(path, **options):
    frame = pd.read_excel(path, dtype=object, **options)
    rows = [tuple(normalized(v) for v in row) for row in frame.itertuples(index=False, name=None)]
    return list(frame.columns), rows


def streamed_rows(path, profile, sheet_name=None):
    with open_source(Path(path), profile, sheet_name) as source:
        width = len(source.columns)
        rows = [tuple(normalized(v) for v in row) + (None,) * (width - len(row))
                for row in source.rows]
        return list(source.columns), rows


def write_workbook(path: Path, rows: list[list], sheet: str = "Ventas") -> Path:
    book = openpyxl.Workbook()
    book.active.title = sheet
    for row in rows:
        book.active.append(row)
    book.save(path)
    return path


# --- Excel: mismos valores que pandas ------------------------------------------

def test_excel_rows_are_read_like_pandas(tmp_path):
    path = write_workbook(tmp_path / "datos.xlsx", [
        ["Fecha", "Doc", "Importe", "Doc", None, "Nota"],      # Repetida y sin nombre.
        [datetime(2025, 6, 14, 10, 30), "T1", 2.0, "x", "y", "NA"],
        [datetime(2025, 6, 14, 11, 0), 1001, 2.5, None, None, "#N/A"],
        [],                                                     # Vacía en medio.
        ["2025-06-15", "T3", True, "", "", "null"],
        ["2025-06-16", "T4"],                                   # Más corta.
        [None, None, None],
        [],                                                     # Vacías al final.
    ])
    path_book = openpyxl.load_workbook(path)
    path_book.active["C3"].value = "#DIV/0!"                     # Celda con error.
    path_book.save(path)

    assert streamed_rows(path, ONLINE_RETAIL) == pandas_rows(path)


def test_excel_skip_rows_and_sheet_name_like_pandas(tmp_path):
    path = write_workbook(tmp_path / "datos.xlsx", [
        ["Informe de ventas"], [], ["Fecha", "Doc"], ["2025-06-14", "T1"]], sheet="Hoja 2")
    profile = ONLINE_RETAIL.model_copy(update={"skip_rows": 2, "sheet_name": "Hoja 2"})

    assert streamed_rows(path, profile) == pandas_rows(path, skiprows=2, sheet_name="Hoja 2")


def test_an_excel_sheet_that_does_not_exist_is_a_format_error(tmp_path):
    from app.services.imports.pipeline import SourceFormatError
    path = write_workbook(tmp_path / "datos.xlsx", [["Fecha"], ["2025-06-14"]])
    with pytest.raises(SourceFormatError, match="Otra"):
        streamed_rows(path, ONLINE_RETAIL.model_copy(update={"sheet_name": "Otra"}))


# --- El tamaño del bloque no cambia el resultado ---------------------------------

def same(a: ImportResult, b: ImportResult) -> None:
    assert [dataclasses.astuple(x) for x in a.lines] == [dataclasses.astuple(x) for x in b.lines]
    assert a.issues == b.issues
    assert a.summary == b.summary


def tpv_as_excel(tmp_path) -> Path:
    with (EXAMPLES / "tpv_tienda_cases.csv").open(encoding=TPV.encoding, newline="") as handle:
        # Sin las líneas en blanco: pandas.read_csv se las salta, en Excel contarían.
        rows = [row for row in csv.reader(handle, delimiter=TPV.csv_delimiter) if row]
    return write_workbook(tmp_path / "tpv.xlsx", rows)


@pytest.mark.parametrize("name, profile", [("online_retail_cases.csv", ONLINE_RETAIL),
                                           ("tpv_tienda_cases.csv", TPV)])
def test_the_chunk_size_does_not_change_the_result(name, profile):
    path = EXAMPLES / name
    same(run_import(path, profile, chunk_rows=1), run_import(path, profile))
    same(run_import(path, profile, chunk_rows=3), run_import(path, profile))


def test_an_excel_file_gives_the_same_result_as_its_csv(tmp_path):
    from_csv = run_import(EXAMPLES / "tpv_tienda_cases.csv", TPV)
    from_excel = run_import(tpv_as_excel(tmp_path), TPV, chunk_rows=2)

    assert [dataclasses.astuple(x) for x in from_excel.lines] == \
        [dataclasses.astuple(x) for x in from_csv.lines]
    assert from_excel.issues == from_csv.issues


class Collect:
    def __init__(self):
        self.line_chunks, self.issue_chunks = [], []

    def lines(self, lines):
        self.line_chunks.append(list(lines))

    def issues(self, issues):
        self.issue_chunks.append(list(issues))


def test_lines_are_delivered_in_chunks_of_at_most_the_chunk_size():
    sink = Collect()
    summary = stream_import(EXAMPLES / "tpv_tienda_cases.csv", TPV, sink, chunk_rows=4)

    assert all(1 <= len(chunk) <= 4 for chunk in sink.line_chunks)
    assert sum(map(len, sink.line_chunks)) == summary.rows_imported == 9
    assert len(sink.line_chunks) >= 3


def test_too_many_rows_stops_the_import_and_counts_them_all():
    sink = Collect()
    with pytest.raises(TooManyRows) as raised:
        stream_import(EXAMPLES / "tpv_tienda_cases.csv", TPV, sink, chunk_rows=2, max_rows=5)

    assert raised.value.rows == 16
    assert "16 filas" in str(raised.value) and "5" in str(raised.value)
    assert sum(map(len, sink.line_chunks)) <= 5
