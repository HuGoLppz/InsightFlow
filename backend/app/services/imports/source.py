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

Las filas se numeran como las enseña una hoja de cálculo, también en un CSV: una línea en
blanco es una fila, y un texto entre comillas con saltos de línea, una sola.

Cada fila es una tupla con un valor por columna (las más cortas se completan con
vacíos). Los valores no se convierten: eso lo hace el pipeline.

Cómo leer el archivo (codificación, separador, filas antes de la cabecera y hoja)
son las `ReadOptions`. El importador las saca del perfil; el asistente las prueba
antes de que exista un perfil (inspection.py).
"""

from __future__ import annotations

import csv
import math
import re
import zipfile
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from itertools import islice
from pathlib import Path

import pandas as pd

from app.i18n import _, msg
from app.services.imports.profile import ImportProfile

CHUNK_ROWS = 10_000
_LONGEST_FIRST_LINE = 64 * 1024     # Caracteres: no se lee más para ver cómo acaba.
_PANDAS_FIELD_COUNT = re.compile(r"Expected (\d+) fields in line (\d+), saw (\d+)")

# Un .xlsx es un ZIP: con poco tamaño puede ocupar muchísimo al abrirlo (T39). Online
# Retail, con 541.909 filas, tiene 176 MB de hoja y 0,3 MB de lo demás. Las hojas se leen
# por partes; los textos compartidos y los estilos, enteros en memoria: su límite es menor.
MAX_SHEET_BYTES = 1024 * 1024 * 1024
MAX_OTHER_PARTS_BYTES = 50 * 1024 * 1024
# Un Excel normal se comprime unas 10 veces. Las partes pequeñas no se miran.
MAX_COMPRESSION_RATIO = 100
_RATIO_CHECKED_FROM = 10 * 1024 * 1024
MAX_EXCEL_ROWS = 1_048_576      # Las que admite una hoja de Excel.
# Lo que puede lanzar openpyxl con un archivo dañado: no comprueba lo que lee. SyntaxError es
# el XML mal formado (ElementTree.ParseError); OSError, un ZIP que no contiene un libro.
_DAMAGED_EXCEL = (zipfile.BadZipFile, zlib.error, EOFError, OSError, RuntimeError, SyntaxError,
                  LookupError, ValueError, TypeError, AttributeError, OverflowError)

# Textos que pandas.read_excel trata como celda vacía (pandas._libs.parsers.STR_NA_VALUES).
_NA_TEXTS = frozenset({
    "", "#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan", "1.#IND",
    "1.#QNAN", "<NA>", "N/A", "NA", "NULL", "NaN", "None", "n/a", "nan", "null"})  # i18n: no


class SourceFormatError(Exception):
    """El archivo no se puede procesar: formato, codificación, hoja o columnas."""


@dataclass
class Source:
    columns: list
    rows: Iterator[tuple]
    first_row: int      # Número en el archivo de la primera fila de datos.


@dataclass(frozen=True)
class ReadOptions:
    """Cómo leer el archivo. En un Excel solo cuentan `skip_rows` y `sheet_name`."""

    encoding: str = "utf-8"
    csv_delimiter: str = ","
    skip_rows: int = 0
    sheet_name: str | None = None      # None = la primera hoja.

    @classmethod
    def of(cls, profile: ImportProfile) -> ReadOptions:
        return cls(encoding=profile.encoding, csv_delimiter=profile.csv_delimiter,
                   skip_rows=profile.skip_rows, sheet_name=profile.sheet_name)


@contextmanager
def open_source(path: Path, profile: ImportProfile, sheet_name: str | None = None,
                chunk_rows: int = CHUNK_ROWS) -> Iterator[Source]:
    """Abre el archivo como dice el perfil y da sus columnas y un iterador de sus filas."""
    options = ReadOptions.of(profile)
    if sheet_name is not None:
        options = replace(options, sheet_name=sheet_name)
    with open_table(path, options, chunk_rows) as source:
        yield source


@contextmanager
def open_table(path: Path, options: ReadOptions, chunk_rows: int = CHUNK_ROWS) -> Iterator[Source]:
    """Abre el archivo con unas opciones de lectura y da sus columnas y sus filas."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        yield _csv_source(path, options, chunk_rows)
    elif suffix == ".xlsx":
        with open_workbook(path) as book:
            yield _excel_source(book, options.sheet_name if options.sheet_name is not None else 0,
                                options.skip_rows)
    else:
        raise SourceFormatError(msg("formato no admitido: «{format}». Se admiten .csv y .xlsx",
                                    format=suffix))


# --- CSV ----------------------------------------------------------------------------

def wrong_encoding(encoding: str) -> SourceFormatError:
    return SourceFormatError(msg(
        "el archivo no está en la codificación «{encoding}». Los archivos exportados por programas "
        "de Windows en español suelen estar en «cp1252»", encoding=encoding))


def python_encoding(encoding: str) -> str:
    """utf-8-sig acepta también la marca BOM que añaden Excel y otros programas."""
    return "utf-8-sig" if encoding.lower().replace("_", "-") in ("utf-8", "utf8") else encoding


def _csv_source(path: Path, read: ReadOptions, chunk_rows: int) -> Source:
    encoding = python_encoding(read.encoding)
    options = {"sep": read.csv_delimiter, "dtype": str, "keep_default_na": False, "encoding": encoding}

    try:
        count_blank = not _has_doubled_line_ends(path, encoding)
        options["skip_blank_lines"] = not count_blank
        options["skiprows"] = read.skip_rows + (
            _blank_lines_before_header(path, encoding, read) if count_blank else 0)
        columns = list(pd.read_csv(path, nrows=0, **options).columns)
        _check_first_row_width(path, options, len(columns))
    except UnicodeError:
        raise wrong_encoding(read.encoding) from None
    except pd.errors.EmptyDataError:
        raise SourceFormatError(msg("el archivo está vacío: no tiene ni siquiera la fila de cabecera")) \
            from None

    def rows() -> Iterator[tuple]:
        blank, blank_run = ("",) * len(columns), 0      # Las del final del archivo no cuentan.
        try:
            for chunk in pd.read_csv(path, chunksize=chunk_rows, **options):
                for row in chunk.itertuples(index=False, name=None):
                    if not row[0].strip() and not any(row[1:]):
                        blank_run += 1
                        continue
                    for _i in range(blank_run):
                        yield blank
                    blank_run = 0
                    yield row
            if blank_run:       # Una fila de solo separadores («;;;») sí cuenta, también al final.
                at_end = _blank_lines_at_end(path, encoding, read.csv_delimiter) if count_blank else 0
                for _i in range(blank_run - at_end):
                    yield blank
        except UnicodeError:
            raise wrong_encoding(read.encoding) from None
        except pd.errors.ParserError as exc:
            raise _unreadable_csv(exc) from None

    return Source(columns, rows(), first_row=options["skiprows"] + 2)


def _has_doubled_line_ends(path: Path, encoding: str) -> bool:
    """Si las líneas acaban en «\\r\\r\\n»: algunos programas de Windows convierten dos veces los
    saltos de línea. pandas ve una línea en blanco entre cada dos, que no lo es."""
    with path.open(encoding=encoding, newline="\n") as file:
        return file.readline(_LONGEST_FIRST_LINE).endswith("\r\r\n")


def _blank_lines_before_header(path: Path, encoding: str, read: ReadOptions) -> int:
    """Las líneas en blanco entre las filas omitidas y la cabecera. pandas se las salta sin
    decirlo, y las filas quedarían numeradas de menos."""
    with path.open(encoding=encoding, newline="") as file:
        try:
            for blank, row in enumerate(islice(csv.reader(file, delimiter=read.csv_delimiter),
                                               read.skip_rows, None)):
                if len(row) > 1 or "".join(row).strip():
                    return blank
        except csv.Error:       # Un campo enorme: no es una línea en blanco, y pandas lo explicará.
            pass
    return 0


def _blank_lines_at_end(path: Path, encoding: str, delimiter: str) -> int:
    blank = 0
    with path.open(encoding=encoding) as file:
        for line in file:
            # El separador puede ser un tabulador, que `strip` también quita.
            blank = 0 if delimiter in line or line.strip() else blank + 1
    return blank


def _check_first_row_width(path: Path, options: dict, header_width: int) -> None:
    """Si la primera fila de datos tiene más campos que la cabecera, pandas toma los
    de más como índice y desplaza los valores de columna sin avisar (con las filas
    siguientes, sí da error). Se comprueba aparte, antes de leer."""
    first = options | {"skiprows": options["skiprows"] + 1, "header": None, "nrows": 1,
                       "skip_blank_lines": True}
    try:
        width = pd.read_csv(path, **first).shape[1]
    except pd.errors.EmptyDataError:
        return                                  # Solo hay cabecera.
    except pd.errors.ParserError as exc:
        raise _unreadable_csv(exc) from None
    if width > header_width:
        raise SourceFormatError(msg(
            "no se puede leer el archivo: la primera línea de datos tiene {width} campos y la cabecera, "
            "{header}. Revisa el separador y las filas que hay antes de la cabecera",
            width=width, header=header_width))


def _unreadable_csv(exc: pd.errors.ParserError) -> SourceFormatError:
    match = _PANDAS_FIELD_COUNT.search(str(exc))
    if match is None:
        return SourceFormatError(msg("no se puede leer el archivo como CSV. Revisa el separador y las "
                                     "filas que hay antes de la cabecera"))
    expected, line, seen = match.groups()
    return SourceFormatError(msg("no se puede leer el archivo: la línea {line} tiene {seen} campos y la "
                             "cabecera, {expected}. Revisa el separador y las filas que hay antes "
                             "de la cabecera", line=line, seen=seen, expected=expected))


# --- Excel ----------------------------------------------------------------------------

@contextmanager
def open_workbook(path: Path):
    """Abre un .xlsx en modo de solo lectura. Un archivo que no lo es se explica."""
    import openpyxl
    # Abierto aquí y no por openpyxl, que si falla al leerlo no lo cierra: en Windows no se
    # podría borrar después.
    with path.open("rb") as file:
        try:
            _check_decompressed_size(path)
            book = openpyxl.load_workbook(file, read_only=True, data_only=True, keep_links=False)
        except _DAMAGED_EXCEL:
            raise _damaged_excel() from None
        try:
            yield book
        finally:
            book.close()


def _damaged_excel() -> SourceFormatError:
    return SourceFormatError(msg("no se puede leer el archivo como Excel (.xlsx): está dañado o no es "
                                 "un libro de Excel, aunque lo diga su extensión"))


def _check_decompressed_size(path: Path) -> None:
    """Rechaza el archivo antes de abrirlo si descomprimido es demasiado grande.

    Basta con los tamaños que declara el ZIP: zipfile no lee de cada parte más de lo
    declarado."""
    sheets = others = 0
    with zipfile.ZipFile(path) as parts:
        for part in parts.infolist():
            if part.filename.startswith("xl/worksheets/"):
                sheets += part.file_size
            else:
                others += part.file_size
            if (part.file_size > _RATIO_CHECKED_FROM
                    and part.file_size > part.compress_size * MAX_COMPRESSION_RATIO):
                raise SourceFormatError(msg("no se puede leer el Excel: está comprimido mucho más de lo "
                                        "normal. Ábrelo y guárdalo de nuevo, o expórtalo como CSV"))
    if sheets > MAX_SHEET_BYTES or others > MAX_OTHER_PARTS_BYTES:
        raise SourceFormatError(msg("el Excel es demasiado grande una vez descomprimido: divídelo en "
                                "varios archivos o expórtalo como CSV"))


def worksheet(book, sheet: str | int):
    """La hoja pedida, por nombre o por posición. Si no está, se dice cuáles hay."""
    try:
        found = book.worksheets[sheet] if isinstance(sheet, int) else book[sheet]
    except (KeyError, IndexError):
        names = ", ".join(_("«{name}»", name=name) for name in book.sheetnames)
        raise SourceFormatError(msg("no se puede leer la hoja «{sheet}»: el archivo no la tiene. "
                                    "Hojas del archivo: {names}", sheet=str(sheet), names=names)) from None
    # Las dimensiones declaradas en el archivo pueden ser falsas: openpyxl las deduce al leer.
    found.reset_dimensions()
    return found


def _excel_source(book, sheet: str | int, skip_rows: int) -> Source:
    raw_rows = sheet_rows(worksheet(book, sheet))
    for _i in range(skip_rows):
        next(raw_rows, None)
    header = _converted(next(raw_rows, ()))
    columns = _column_names(header)
    return Source(columns, _excel_rows(raw_rows, len(columns)), first_row=skip_rows + 2)


def sheet_rows(sheet, **options) -> Iterator:
    """Las filas de una hoja. openpyxl la lee a medida que se recorre: aquí aparecen los
    daños del archivo que no se ven al abrirlo.

    También da una fila vacía por cada una que falte hasta el número que diga el archivo:
    con uno falso, no terminaría nunca."""
    raw_rows = sheet.iter_rows(**options)
    for _i in range(MAX_EXCEL_ROWS):
        try:
            cells = next(raw_rows)
        except StopIteration:
            return
        except _DAMAGED_EXCEL:
            raise _damaged_excel() from None
        yield cells
    if next(raw_rows, None) is not None:
        raise SourceFormatError(msg("no se puede leer el Excel: la hoja dice tener más de 1.048.576 "
                                "filas, que es el máximo de Excel"))


def _excel_rows(raw_rows, width: int) -> Iterator[tuple]:
    empty_run = 0       # Filas vacías seguidas: solo cuentan si después hay datos.
    for cells in raw_rows:
        values = _converted(cells)
        if not values:
            empty_run += 1
            continue
        for _i in range(empty_run):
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
        if not math.isfinite(value):        # 1E400 en el archivo: lo rechaza parsing.py.
            return value
        as_int = int(value)
        return as_int if as_int == value else float(value)
    if isinstance(value, str) and value in _NA_TEXTS:
        return None
    return value


def _column_names(header: list) -> list[str]:
    """Los nombres, siempre como texto: una cabecera puede ser un número (2024) o una fecha, y
    el perfil guarda el nombre que enseña el asistente."""
    names, seen = [], set()
    for position, value in enumerate(header):
        name = f"Unnamed: {position}" if value is None else str(value)
        base, copy = name, 0
        while name in seen:
            copy += 1
            name = f"{base}.{copy}"
        seen.add(name)
        names.append(name)
    return names
