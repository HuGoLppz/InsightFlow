"""Lectura del archivo de origen fila a fila (etapa E, tarea E3).

El importador no carga el archivo entero en memoria: recorre sus filas.

- CSV: pandas por bloques (`chunksize`), con las mismas opciones que antes.
- Excel: openpyxl en modo de solo lectura. Imita lo que hacía pandas.read_excel,
  para que el resultado sea idéntico:
  - números enteros como int y el resto como float; celdas con error y textos
    que pandas considera vacíos («NA», «#N/A», «null»…) como vacíos;
  - la primera fila (tras `skip_rows`) da los nombres de columna; las vacías se
    llaman «Unnamed: n» y las repetidas «Nombre.1», «Nombre.2»…;
  - las filas vacías del final no cuentan; las de en medio, sí.

Cada fila es una tupla con un valor por columna (las más cortas se completan con
vacíos). Los valores no se convierten: eso lo hace el pipeline.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from app.services.imports.profile import ImportProfile

CHUNK_ROWS = 10_000

# Textos que pandas.read_excel trata como celda vacía (pandas._libs.parsers.STR_NA_VALUES).
_NA_TEXTS = frozenset({
    "", "#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan", "1.#IND",
    "1.#QNAN", "<NA>", "N/A", "NA", "NULL", "NaN", "None", "n/a", "nan", "null"})


class SourceFormatError(Exception):
    """El archivo no se puede procesar: formato, codificación, hoja o columnas."""


@dataclass
class Source:
    columns: list
    rows: Iterator[tuple]


@contextmanager
def open_source(path: Path, profile: ImportProfile, sheet_name: str | None = None,
                chunk_rows: int = CHUNK_ROWS) -> Iterator[Source]:
    """Abre el archivo y da sus columnas y un iterador de sus filas."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        yield _csv_source(path, profile, chunk_rows)
    elif suffix == ".xlsx":
        import openpyxl
        book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            yield _excel_source(book, sheet_name if sheet_name is not None
                                else (profile.sheet_name or 0), profile.skip_rows)
        finally:
            book.close()
    else:
        raise SourceFormatError(f"formato no admitido: «{suffix}». Se admiten .csv y .xlsx")


# --- CSV ----------------------------------------------------------------------------

def _csv_source(path: Path, profile: ImportProfile, chunk_rows: int) -> Source:
    # utf-8-sig acepta también la marca BOM que añaden Excel y otros programas.
    encoding = ("utf-8-sig" if profile.encoding.lower().replace("_", "-") in ("utf-8", "utf8")
                else profile.encoding)
    options = {"sep": profile.csv_delimiter, "dtype": str, "keep_default_na": False,
               "encoding": encoding, "skiprows": profile.skip_rows}

    def wrong_encoding() -> SourceFormatError:
        return SourceFormatError(
            f"el archivo no está en la codificación «{profile.encoding}» que indica el perfil. "
            "Los archivos exportados por programas de Windows en español suelen estar en «cp1252»")

    try:
        columns = list(pd.read_csv(path, nrows=0, **options).columns)
    except UnicodeDecodeError:
        raise wrong_encoding() from None

    def rows() -> Iterator[tuple]:
        try:
            for chunk in pd.read_csv(path, chunksize=chunk_rows, **options):
                yield from chunk.itertuples(index=False, name=None)
        except UnicodeDecodeError:
            raise wrong_encoding() from None

    return Source(columns, rows())


# --- Excel ----------------------------------------------------------------------------

def _excel_source(book, sheet: str | int, skip_rows: int) -> Source:
    try:
        worksheet = book.worksheets[sheet] if isinstance(sheet, int) else book[sheet]
    except (KeyError, IndexError):
        found = ", ".join(f"«{name}»" for name in book.sheetnames)
        raise SourceFormatError(f"no se puede leer la hoja «{sheet}»: el archivo no la tiene. "
                                f"Hojas del archivo: {found}") from None
    # Las dimensiones declaradas en el archivo pueden ser falsas: openpyxl las deduce al leer.
    worksheet.reset_dimensions()
    raw_rows = worksheet.iter_rows()
    for _ in range(skip_rows):
        next(raw_rows, None)
    header = _converted(next(raw_rows, ()))
    columns = _column_names(header)
    return Source(columns, _excel_rows(raw_rows, len(columns)))


def _excel_rows(raw_rows, width: int) -> Iterator[tuple]:
    empty_run = 0       # Filas vacías seguidas: solo cuentan si después hay datos.
    for cells in raw_rows:
        values = _converted(cells)
        if not values:
            empty_run += 1
            continue
        for _ in range(empty_run):
            yield (None,) * width
        empty_run = 0
        yield tuple(values) + (None,) * (width - len(values))


def _converted(cells) -> list:
    """Valores de una fila como los daba pandas, sin los vacíos del final."""
    values = [_cell_value(cell) for cell in cells]
    while values and values[-1] is None:
        values.pop()
    return values


def _cell_value(cell):
    value = cell.value
    if value is None or cell.data_type == "e":          # Vacía o con error (#DIV/0!…).
        return None
    if cell.data_type == "n" and not isinstance(value, bool):
        as_int = int(value)
        return as_int if as_int == value else float(value)
    if isinstance(value, str) and value in _NA_TEXTS:
        return None
    return value


def _column_names(header: list) -> list:
    names, seen = [], set()
    for position, value in enumerate(header):
        name = f"Unnamed: {position}" if value is None else value
        base, copy = name, 0
        while name in seen:
            copy += 1
            name = f"{base}.{copy}"
        seen.add(name)
        names.append(name)
    return names
