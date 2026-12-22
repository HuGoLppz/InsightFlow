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

Cómo leer el archivo (codificación, separador, filas antes de la cabecera y hoja)
son las `ReadOptions`. El importador las saca del perfil; el asistente las prueba
antes de que exista un perfil (inspection.py).
"""

from __future__ import annotations

import math
import re
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd

from app.services.imports.profile import ImportProfile

CHUNK_ROWS = 10_000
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
        raise SourceFormatError(f"formato no admitido: «{suffix}». Se admiten .csv y .xlsx")


# --- CSV ----------------------------------------------------------------------------

def wrong_encoding(encoding: str) -> SourceFormatError:
    return SourceFormatError(
        f"el archivo no está en la codificación «{encoding}». Los archivos exportados por "
        "programas de Windows en español suelen estar en «cp1252»")


def python_encoding(encoding: str) -> str:
    """utf-8-sig acepta también la marca BOM que añaden Excel y otros programas."""
    return "utf-8-sig" if encoding.lower().replace("_", "-") in ("utf-8", "utf8") else encoding


def _csv_source(path: Path, read: ReadOptions, chunk_rows: int) -> Source:
    options = {"sep": read.csv_delimiter, "dtype": str, "keep_default_na": False,
               "encoding": python_encoding(read.encoding), "skiprows": read.skip_rows}

    try:
        columns = list(pd.read_csv(path, nrows=0, **options).columns)
        _check_first_row_width(path, options, len(columns))
    except UnicodeDecodeError:
        raise wrong_encoding(read.encoding) from None
    except pd.errors.EmptyDataError:
        raise SourceFormatError("el archivo está vacío: no tiene ni siquiera la fila de cabecera") \
            from None

    def rows() -> Iterator[tuple]:
        try:
            for chunk in pd.read_csv(path, chunksize=chunk_rows, **options):
                yield from chunk.itertuples(index=False, name=None)
        except UnicodeDecodeError:
            raise wrong_encoding(read.encoding) from None
        except pd.errors.ParserError as exc:
            raise _unreadable_csv(exc) from None

    return Source(columns, rows())


def _check_first_row_width(path: Path, options: dict, header_width: int) -> None:
    """Si la primera fila de datos tiene más campos que la cabecera, pandas toma los
    de más como índice y desplaza los valores de columna sin avisar (con las filas
    siguientes, sí da error). Se comprueba aparte, antes de leer."""
    first = options | {"skiprows": options["skiprows"] + 1, "header": None, "nrows": 1}
    try:
        width = pd.read_csv(path, **first).shape[1]
    except pd.errors.EmptyDataError:
        return                                  # Solo hay cabecera.
    except pd.errors.ParserError as exc:
        raise _unreadable_csv(exc) from None
    if width > header_width:
        raise SourceFormatError(
            f"no se puede leer el archivo: la primera línea de datos tiene {width} campos y la "
            f"cabecera, {header_width}. {_CSV_HINT}")


_CSV_HINT = "Revisa el separador y las filas que hay antes de la cabecera"


def _unreadable_csv(exc: pd.errors.ParserError) -> SourceFormatError:
    match = _PANDAS_FIELD_COUNT.search(str(exc))
    if match is None:
        return SourceFormatError(f"no se puede leer el archivo como CSV. {_CSV_HINT}")
    expected, line, seen = match.groups()
    return SourceFormatError(f"no se puede leer el archivo: la línea {line} tiene {seen} campos y "
                             f"la cabecera, {expected}. {_CSV_HINT}")


# --- Excel ----------------------------------------------------------------------------

@contextmanager
def open_workbook(path: Path):
    """Abre un .xlsx en modo de solo lectura. Un archivo que no lo es se explica."""
    import openpyxl
    from openpyxl.utils.exceptions import InvalidFileException
    try:
        _check_decompressed_size(path)
        book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    except (zipfile.BadZipFile, InvalidFileException, KeyError):
        raise SourceFormatError("no se puede leer el archivo como Excel (.xlsx): está dañado o "
                                "no es un libro de Excel, aunque lo diga su extensión") from None
    try:
        yield book
    finally:
        book.close()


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
                raise SourceFormatError("no se puede leer el Excel: está comprimido mucho más de lo "
                                        "normal. Ábrelo y guárdalo de nuevo, o expórtalo como CSV")
    if sheets > MAX_SHEET_BYTES or others > MAX_OTHER_PARTS_BYTES:
        raise SourceFormatError("el Excel es demasiado grande una vez descomprimido: divídelo en "
                                "varios archivos o expórtalo como CSV")


def worksheet(book, sheet: str | int):
    """La hoja pedida, por nombre o por posición. Si no está, se dice cuáles hay."""
    try:
        found = book.worksheets[sheet] if isinstance(sheet, int) else book[sheet]
    except (KeyError, IndexError):
        names = ", ".join(f"«{name}»" for name in book.sheetnames)
        raise SourceFormatError(f"no se puede leer la hoja «{sheet}»: el archivo no la tiene. "
                                f"Hojas del archivo: {names}") from None
    # Las dimensiones declaradas en el archivo pueden ser falsas: openpyxl las deduce al leer.
    found.reset_dimensions()
    return found


def _excel_source(book, sheet: str | int, skip_rows: int) -> Source:
    raw_rows = _limited(worksheet(book, sheet).iter_rows())
    for _ in range(skip_rows):
        next(raw_rows, None)
    header = _converted(next(raw_rows, ()))
    columns = _column_names(header)
    return Source(columns, _excel_rows(raw_rows, len(columns)))


def _limited(raw_rows) -> Iterator:
    """openpyxl da una fila vacía por cada una que falte hasta el número que diga el
    archivo: con uno falso, no terminaría nunca."""
    for position, cells in enumerate(raw_rows, start=1):
        if position > MAX_EXCEL_ROWS:
            raise SourceFormatError("no se puede leer el Excel: la hoja dice tener más de "
                                    "1.048.576 filas, que es el máximo de Excel")
        yield cells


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
        if not math.isfinite(value):        # 1E400 en el archivo: lo rechaza parsing.py.
            return value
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
