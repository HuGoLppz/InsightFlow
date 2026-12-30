"""Cómo están escritos los números y las fechas de un archivo, deducido de sus valores (D97, D133).

Solo se da por sabido lo que dicen todos los valores: «1.234» puede ser mil doscientos treinta
y cuatro o uno con tres decimales, y «02/01/2025» el 2 de enero o el 1 de febrero. Entonces se
devuelve la duda, y el asistente la pregunta (InsightFlow.md §6.2).
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass, field

from app.services.imports.parsing import ParseError, parse_local_datetime

DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S %z", "%Y-%m-%d %H:%M %z",
    "%d/%m/%Y %H:%M:%S", "%m/%d/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%m/%d/%Y %H:%M",
    "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y %H:%M:%S", "%m-%d-%Y %H:%M:%S", "%d-%m-%Y", "%m-%d-%Y",
    "%d.%m.%Y %H:%M:%S", "%d.%m.%Y")

# Lo que parse_decimal admite alrededor de las cifras: moneda, paréntesis y signo a cada lado.
_NUMBER = re.compile(r"\(?\s*[€$£¥]?\s*[+-]?\s*\d[\d.,\s]*[€$£¥]?\s*-?\s*\)?")


# Lo mínimo de una fecha: empieza por una cifra, tiene un año de cuatro y ocho caracteres o más.
_MAYBE_DATE = re.compile(r"(?=.{8})\d.*", re.DOTALL)
_YEAR = re.compile(r"\d{4}")


@dataclass(frozen=True)
class ColumnFormat:
    numeric: bool = False           # Todos sus valores son números.
    decimal: str | None = None      # «.» o «,»; None si ningún valor lo dice.
    ambiguous: bool = False         # Hay valores como «1.234», y ninguno lo aclara.
    dates: list[str] = field(default_factory=list)  # Los que leen todas sus fechas; "" = ISO 8601.


def column_format(texts: Collection[str], *, native_numbers: bool = False) -> ColumnFormat:
    """El formato de una columna según sus valores distintos.

    `native_numbers`: además trae números de Excel, que no tienen separador que adivinar."""
    if not texts:
        return ColumnFormat(numeric=native_numbers)
    if all(_NUMBER.fullmatch(text.strip()) for text in texts):
        found, doubtful = _separators(texts)
        certain = next(iter(found)) if len(found) == 1 else None
        # Las fechas sin separadores («20250131») también son cifras.
        return ColumnFormat(True, certain, certain is None and (doubtful or bool(found)),
                            date_formats(texts))
    return ColumnFormat(dates=[] if native_numbers else date_formats(texts))


def decimal_separator(values: Collection[str]) -> str | None:
    """«.» o «,», según cómo estén escritos los importes; None si no se puede saber. Sin
    ningún decimal da igual: «.»."""
    found, doubtful = _separators(values)
    if len(found) == 1:
        return found.pop()
    return None if found or doubtful else "."


def _separators(values: Collection[str]) -> tuple[set[str], bool]:
    """Los separadores decimales seguros, y si hay valores que pueden ser miles o decimales."""
    found: set[str] = set()
    doubtful = False
    for value in values:
        last = re.search(r"([.,])(\d+)\D*$", value)
        if last is None:
            continue
        separator, digits = last.groups()
        other = "." if separator == "," else ","
        if len(digits) != 3 or other in value:
            found.add(separator)
        else:
            doubtful = True     # «1.234»: miles o tres decimales.
    return found, doubtful


def date_formats(values: Collection[str]) -> list[str]:
    """Los formatos con los que se leen todas las fechas; "" es ISO 8601.

    Una que no se lee de ninguna manera («2025-02-30») no cuenta: no aclara nada y dará su error
    al importar. Si son más de la mitad, la columna no es de fechas."""
    def read_by(date_format: str | None) -> set[str]:
        read = set()
        for value in candidates:
            try:
                parse_local_datetime(value, date_format)
            except ParseError:
                continue
            read.add(value)
        return read

    every = set(values)
    candidates = {v for v in every if _MAYBE_DATE.match(v.strip()) and _YEAR.search(v)}
    if not candidates or 2 * len(candidates) < len(every):
        return []                   # Nombres, importes…: no se prueba nada.
    iso = read_by(None)
    if iso == every:      # Lo más corriente: sin probar los demás.
        return [""]
    by_format = {"": iso, **{f: read_by(f) for f in DATE_FORMATS}}
    readable = set().union(*by_format.values())
    if not readable or 2 * len(readable) < len(every):
        return []
    if iso == readable:
        return [""]
    return [f for f, read in by_format.items() if read == readable]
