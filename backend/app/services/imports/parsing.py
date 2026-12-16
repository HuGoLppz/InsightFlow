"""Interpretación de valores sueltos leídos de un archivo de origen.

Un mismo dato puede llegar con tipos distintos: Excel entrega números y fechas
nativos, mientras que un CSV lo entrega todo como texto. Estas funciones
aceptan ambas formas y devuelven siempre el mismo tipo de Python, o lanzan
ParseError con un mensaje comprensible para el usuario.

Reglas en docs/IMPORT_FORMAT.md §2.
"""

from __future__ import annotations

import math
import numbers
import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

import pandas as pd

_NUMERIC_WITH_DECIMALS = re.compile(r"(-?\d+)\.(\d+)")


class ParseError(ValueError):
    """Un valor no se puede interpretar. El mensaje se muestra al usuario."""


def is_missing(value: object) -> bool:
    """None, NaN, NaT o un texto vacío (o solo con espacios)."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def parse_text(value: object) -> str | None:
    """Texto sin espacios al inicio ni al final. Vacío equivale a nulo."""
    if is_missing(value):
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def parse_identifier(value: object) -> str | None:
    """Identificador como texto. Excel puede guardar `17850` como `17850.0`.

    Un identificador numérico con decimales reales (`12345.5`) no tiene sentido
    y se considera un error, en lugar de truncarlo en silencio.
    """
    if is_missing(value):
        return None
    if isinstance(value, bool):
        raise ParseError(f"{value!r} no es un identificador válido")
    if isinstance(value, numbers.Integral):
        return str(int(value))
    if isinstance(value, numbers.Real):
        if not float(value).is_integer():
            raise ParseError(f"el identificador {value} tiene decimales")
        return str(int(value))

    text = str(value).strip()
    match = _NUMERIC_WITH_DECIMALS.fullmatch(text)
    if match:
        whole, decimals = match.groups()
        if decimals.strip("0"):
            raise ParseError(f"el identificador «{text}» tiene decimales")
        return whole
    return text


def parse_decimal(value: object, decimal_separator: str = ".") -> Decimal | None:
    """Número exacto como Decimal. Nunca pasa por float al guardar."""
    if is_missing(value):
        return None
    if isinstance(value, bool):
        raise ParseError(f"{value!r} no es un número válido")
    if isinstance(value, numbers.Integral):
        return Decimal(int(value))
    if isinstance(value, numbers.Real):
        if not math.isfinite(value):
            raise ParseError(f"{value} no es un número válido")
        # repr() da la representación más corta que identifica al float:
        # 2.55 -> "2.55", y no el valor binario 2.54999999999999982...
        return Decimal(repr(float(value)))

    text = str(value).strip()
    normalized = text.replace(decimal_separator, ".") if decimal_separator != "." else text
    try:
        number = Decimal(normalized)
    except InvalidOperation:
        raise ParseError(f"«{text}» no es un número válido") from None
    if not number.is_finite():
        raise ParseError(f"«{text}» no es un número válido")
    return number


def parse_datetime(
    value: object,
    tz: ZoneInfo,
    date_format: str | None = None,
) -> datetime | None:
    """Fecha y hora en UTC.

    Si el valor no indica zona horaria, se interpreta en `tz`. Si esa hora es
    ambigua o no existe por un cambio de horario, se lanza ParseError en lugar
    de adivinar.

    `date_format` (formato de strptime) solo se usa con texto. Sin formato, el
    texto debe estar en ISO 8601, por ejemplo `2011-06-14 10:37:00`.
    """
    if is_missing(value):
        return None

    if isinstance(value, pd.Timestamp):
        value = value.to_pydatetime()
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, date):
        moment = datetime.combine(value, datetime.min.time())
    elif isinstance(value, str):
        text = value.strip()
        try:
            moment = (datetime.strptime(text, date_format) if date_format
                      else datetime.fromisoformat(text))
        except ValueError:
            raise ParseError(f"«{text}» no es una fecha reconocible") from None
    else:
        raise ParseError(f"{value!r} no es una fecha reconocible")

    if moment.tzinfo is None:
        moment = _localize(moment, tz)
    return moment.astimezone(timezone.utc)


def _localize(naive: datetime, tz: ZoneInfo) -> datetime:
    """Asigna la zona `tz` a una hora local, rechazando horas ambiguas o inexistentes."""
    first = naive.replace(tzinfo=tz, fold=0)
    second = naive.replace(tzinfo=tz, fold=1)

    # Una hora inexistente "salta" al ir a UTC y volver: 01:30 pasa a ser 02:30.
    round_trip = first.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
    if round_trip != naive:
        raise ParseError(f"la hora {naive:%Y-%m-%d %H:%M} no existe en {tz.key} "
                         "por el cambio al horario de verano")
    # Una hora ambigua existe dos veces, con dos desfases distintos.
    if first.utcoffset() != second.utcoffset():
        raise ParseError(f"la hora {naive:%Y-%m-%d %H:%M} es ambigua en {tz.key} "
                         "por el cambio al horario de invierno")
    return first
