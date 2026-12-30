"""Leer un archivo sin importarlo: lo que necesita el asistente (InsightFlow.md §6.2, T36).

No guarda nada. Dice:

- cómo se ha leído: formato, hojas del Excel, codificación, separador y filas
  antes de la cabecera. Lo que el usuario no indica se detecta, y él lo corrige
  si hace falta;
- las columnas, las primeras filas como texto y, de las columnas con pocos
  valores distintos, cuáles son (para traducir los estados, por ejemplo);
- qué perfiles de la empresa encajan con el archivo, cada uno leído con sus
  propias opciones, y qué columnas les faltan a los demás;
- qué columna parece corresponder a cada campo interno (D39);
- cómo están escritos los números y las fechas de cada columna (D133).

Solo se recorren las primeras `scan_rows` filas: es una vista previa, no una
validación. La validación de todo el archivo la hace la importación.
"""

from __future__ import annotations

import codecs
import csv
import io
import re
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, time
from itertools import islice
from pathlib import Path
from typing import Literal

from app.i18n import N_, _, msg
from app.services.imports.guesses import ColumnFormat, column_format
from app.services.imports.profile import UNUSABLE_DELIMITERS, ImportProfile, is_text_encoding
from app.services.imports.source import (ReadOptions, SourceFormatError, open_table, open_workbook,
                                         python_encoding, sheet_rows, worksheet, wrong_encoding)
from app.services.imports.suggestions import suggest_columns
from app.services.imports.templates import TemplateFit, fit_templates

SAMPLE_ROWS = 20                # Filas de muestra que se devuelven.
SCAN_ROWS = 10_000              # Filas que se recorren para los valores distintos.
MAX_DISTINCT_VALUES = 20        # Más valores distintos que estos: la columna no los lista.
DETECTABLE_ENCODINGS = ("utf-8", "cp1252")
DELIMITERS = (",", ";", "\t", "|")
_HEAD_BYTES = 64 * 1024         # Lo que se lee del CSV para detectar el separador y el título.
_HEADER_SEARCH_ROWS = 20        # Filas en las que se busca la cabecera.
_DECODE_CHUNK = 1024 * 1024
_LINE_END = re.compile(r"\r\r\n|\r\n?")       # «\r\r\n»: ver source._has_doubled_line_ends.
INVALID_PROFILE = N_("este perfil no es válido: se guardó con una opción que ya no se admite. "
                   "Crea otro para importar el archivo")


@dataclass(frozen=True)
class ReadingChoices:
    """Lo que el usuario ha indicado. None = que se detecte (o la primera hoja)."""

    sheet_name: str | None = None
    encoding: str | None = None
    csv_delimiter: str | None = None
    skip_rows: int | None = None


@dataclass(frozen=True)
class Reading:
    """Cómo se ha leído el archivo. En un Excel no hay codificación ni separador."""

    encoding: str | None
    csv_delimiter: str | None
    skip_rows: int
    sheet_name: str | None


@dataclass(frozen=True)
class ProfileCandidate:
    id: uuid.UUID
    name: str
    profile: ImportProfile | None      # None: se guardó con reglas que ya no son válidas.


@dataclass(frozen=True)
class ProfileFit:
    id: uuid.UUID
    name: str
    missing_columns: list[str]      # Columnas del perfil que el archivo no tiene.
    problem: str | None             # El perfil ni siquiera puede leer el archivo.

    @property
    def fits(self) -> bool:
        return self.problem is None and not self.missing_columns


@dataclass
class Inspection:
    format: Literal["csv", "xlsx"]
    sheets: list[str]
    reading: Reading
    columns: list[str]
    sample_rows: list[list[str | None]]
    distinct_values: dict[str, list[str] | None]
    rows_scanned: int
    scan_complete: bool             # False: el archivo tiene más filas que las recorridas.
    profiles: list[ProfileFit] = field(default_factory=list)
    suggestions: dict[str, str] = field(default_factory=dict)
    templates: list[TemplateFit] = field(default_factory=list)      # D97
    column_formats: dict[str, ColumnFormat] = field(default_factory=dict)       # D133


def inspect_file(path: Path | str, choices: ReadingChoices = ReadingChoices(),
                 profiles: list[ProfileCandidate] | tuple[ProfileCandidate, ...] = (), *,
                 scan_rows: int = SCAN_ROWS) -> Inspection:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        file_format, sheets, reading = "csv", [], _csv_reading(path, choices)
    elif suffix == ".xlsx":
        file_format = "xlsx"
        sheets, reading = _excel_reading(path, choices)
    else:
        raise SourceFormatError(msg("formato no admitido: «{format}». Se admiten .csv y .xlsx",
                                    format=suffix))

    options = ReadOptions(encoding=reading.encoding or "utf-8",
                          csv_delimiter=reading.csv_delimiter or ",",
                          skip_rows=reading.skip_rows, sheet_name=reading.sheet_name)
    with open_table(path, options) as source:
        columns = [str(c) for c in source.columns]
        rows = list(islice(source.rows, scan_rows + 1))
    scan_complete = len(rows) <= scan_rows
    formats = _column_formats(columns, rows[:scan_rows])
    rows = [[_text(v) for v in row] for row in rows[:scan_rows]]

    return Inspection(
        format=file_format, sheets=sheets, reading=reading, columns=columns,
        sample_rows=rows[:SAMPLE_ROWS], distinct_values=_distinct_values(columns, rows),
        rows_scanned=len(rows), scan_complete=scan_complete,
        profiles=[_fit(path, candidate) for candidate in profiles],
        suggestions=suggest_columns(columns),
        templates=fit_templates(path, columns, rows, options), column_formats=formats)


# --- CSV -----------------------------------------------------------------------

def _csv_reading(path: Path, choices: ReadingChoices) -> Reading:
    if choices.encoding is not None and not is_text_encoding(choices.encoding):
        raise SourceFormatError(msg("codificación de caracteres desconocida: «{encoding}»",
                                    encoding=choices.encoding))
    if choices.csv_delimiter is not None and choices.csv_delimiter in UNUSABLE_DELIMITERS:
        raise SourceFormatError(msg("el separador no puede ser una comilla doble, un salto de línea "
                                    "ni un carácter nulo"))
    encoding = choices.encoding or detect_encoding(path)
    head = _head_text(path, encoding)
    delimiter = choices.csv_delimiter or detect_delimiter(head)
    skip_rows = choices.skip_rows
    if skip_rows is None:
        rows = list(islice(csv.reader(io.StringIO(head), delimiter=delimiter), _HEADER_SEARCH_ROWS))
        skip_rows = header_position(rows)
    return Reading(encoding=encoding, csv_delimiter=delimiter, skip_rows=skip_rows, sheet_name=None)


def detect_encoding(path: Path) -> str:
    """La primera de DETECTABLE_ENCODINGS con la que se puede leer todo el archivo."""
    for encoding in DETECTABLE_ENCODINGS:
        if _decodes(path, encoding):
            return encoding
    raise SourceFormatError(msg("no se reconoce la codificación del archivo: indica la codificación "
                                "con la que se exportó, por ejemplo «utf-8» o «cp1252»"))


def _decodes(path: Path, encoding: str) -> bool:
    decoder = codecs.getincrementaldecoder(python_encoding(encoding))()
    try:
        with path.open("rb") as file:
            while chunk := file.read(_DECODE_CHUNK):
                decoder.decode(chunk)
        decoder.decode(b"", final=True)
    except UnicodeError:
        return False
    return True


def _head_text(path: Path, encoding: str) -> str:
    """El principio del archivo como texto, sin la última línea si ha quedado cortada."""
    with path.open("rb") as file:
        data = file.read(_HEAD_BYTES)
        truncated = bool(file.read(1))
    try:
        decoder = codecs.getincrementaldecoder(python_encoding(encoding))()
        text = decoder.decode(data, final=not truncated)
    except UnicodeError:
        raise wrong_encoding(encoding) from None
    if not text.strip():
        raise SourceFormatError(msg("el archivo está vacío: no tiene ni siquiera la fila de cabecera"))
    # Un salto de línea puede ser solo «\r» (exportaciones antiguas de Mac), y csv no lo admite.
    text = _LINE_END.sub("\n", text)
    if truncated and "\n" in text:
        text = text[:text.rfind("\n") + 1]
    return text


def detect_delimiter(text: str) -> str:
    """El separador que divide más líneas en el mismo número de campos (más de uno).

    Con un empate gana el que da más campos, y si ninguno divide nada, la coma."""
    lines = [line for line in text.splitlines() if line.strip()][:_HEADER_SEARCH_ROWS]
    best, best_score = ",", (0, 0)
    for delimiter in DELIMITERS:
        widths = [len(row) for row in csv.reader(lines, delimiter=delimiter)]
        counts = Counter(width for width in widths if width > 1)
        if not counts:
            continue
        width, lines_with_width = max(counts.items(), key=lambda item: (item[1], item[0]))
        if (lines_with_width, width) > best_score:
            best, best_score = delimiter, (lines_with_width, width)
    return best


def header_position(rows: list[list]) -> int:
    """Filas antes de la cabecera: la cabecera es la primera fila con más de la
    mitad de celdas llenas que la fila más llena. Así se salta un título («Ventas
    de enero») y no una cabecera con alguna columna sin nombre."""
    widths = [sum(1 for value in row if _text(value) is not None) for row in rows]
    needed = max(widths, default=0) // 2 + 1
    return next((position for position, width in enumerate(widths) if width >= needed), 0)


# --- Excel ---------------------------------------------------------------------

def _excel_reading(path: Path, choices: ReadingChoices) -> tuple[list[str], Reading]:
    with open_workbook(path) as book:
        sheets = list(book.sheetnames)
        sheet_name = choices.sheet_name if choices.sheet_name is not None else sheets[0]
        skip_rows = choices.skip_rows
        if skip_rows is None:
            rows = sheet_rows(worksheet(book, sheet_name), max_row=_HEADER_SEARCH_ROWS, values_only=True)
            skip_rows = header_position([list(row) for row in rows])
    return sheets, Reading(encoding=None, csv_delimiter=None, skip_rows=skip_rows,
                           sheet_name=sheet_name)


# --- Valores -------------------------------------------------------------------

def _text(value) -> str | None:
    """Un valor tal como se ve en el archivo. Vacío = None."""
    if value is None:
        return None
    if isinstance(value, str):
        return value if value.strip() else None
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, float) and value != value:      # NaN.
        return None
    return str(value)


def _distinct_values(columns: list[str], rows: list[list[str | None]]) -> dict[str, list[str] | None]:
    found: list[set[str] | None] = [set() for _ in columns]
    for row in rows:
        for position, value in enumerate(row[:len(columns)]):
            values = found[position]
            if value is None or values is None:
                continue
            values.add(value)
            if len(values) > MAX_DISTINCT_VALUES:
                found[position] = None
    return {column: None if values is None else sorted(values)
            for column, values in zip(columns, found, strict=True)}


def _column_formats(columns: list[str], rows: list) -> dict[str, ColumnFormat]:
    """Cómo están escritos los valores de cada columna, antes de pasarlos a texto: un número o
    una fecha de Excel no tienen formato que adivinar."""
    formats = {}
    for position, column in enumerate(columns):
        texts: set[str] = set()
        native_numbers = False
        for row in rows:
            value = row[position] if position < len(row) else None
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                native_numbers = native_numbers or value == value       # NaN: vacío.
            elif (text := _text(value)) is not None:
                texts.add(text)
        formats[column] = column_format(texts, native_numbers=native_numbers)
    return formats


# --- Perfiles --------------------------------------------------------------------

def _fit(path: Path, candidate: ProfileCandidate) -> ProfileFit:
    profile = candidate.profile
    if profile is None:
        return ProfileFit(id=candidate.id, name=candidate.name, missing_columns=[],
                          problem=_(INVALID_PROFILE))
    try:
        with open_table(path, ReadOptions.of(profile)) as source:
            columns = source.columns
    except SourceFormatError as exc:
        return ProfileFit(id=candidate.id, name=candidate.name, missing_columns=[], problem=str(exc))
    missing = [column for column in profile.columns.values() if column not in columns]
    return ProfileFit(id=candidate.id, name=candidate.name, missing_columns=missing, problem=None)
