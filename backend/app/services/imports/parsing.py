"""Interpretación de valores sueltos leídos de un archivo de origen.

Un mismo dato puede llegar con tipos distintos: Excel entrega números y fechas
nativos, mientras que un CSV lo entrega todo como texto. Estas funciones
aceptan ambas formas y devuelven siempre el mismo tipo de Python, o lanzan
ParseError con un mensaje comprensible para el usuario.

Reglas en docs/IMPORT_FORMAT.md §2.
"""

from __future__ import annotations

from app.i18n import msg, msg_n
import math
import numbers
import re
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Literal
from zoneinfo import ZoneInfo

import pandas as pd

_NUMERIC_WITH_DECIMALS = re.compile(r"(-?\d+)\.(\d+)")
_PLAIN_NUMBER = re.compile(r"\d+(\.\d+)?")
_CURRENCY_SYMBOLS = "€$£¥"
# Espacios que Excel y algunos programas usan como separador de miles.
_SPACE_VARIANTS = str.maketrans({" ": " ", " ": " "})
# Día 0 de las fechas de Excel (sistema 1900, ya corregido el falso 29/02/1900).
_EXCEL_EPOCH = datetime(1899, 12, 30)
# La última fecha de Excel es el 31/12/9999.
_EXCEL_END = (datetime(9999, 12, 31) - _EXCEL_EPOCH).days

# Un identificador más largo no lo es: suele ser un texto con las comillas sin cerrar.
# Además, el documento va en un índice, y PostgreSQL limita su tamaño.
MAX_IDENTIFIER_LENGTH = 500

NumericDates = Literal["excel_serial"] | None


class ParseError(ValueError):
    """Un valor no se puede interpretar. El mensaje se muestra al usuario."""


def thousands(value: int) -> str:
    """Una cantidad para meter en un mensaje que se guarda, con los miles de quien lo lea."""
    return msg_n("{n}", "{n}", value)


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


def _reject_null_character(value: object) -> None:
    """PostgreSQL no puede guardar el carácter nulo: es un error de la fila y no de la
    carga. El mensaje no repite el valor, porque también se guarda."""
    if isinstance(value, str) and "\0" in value:
        raise ParseError(msg("el valor contiene un carácter nulo, que no se puede guardar"))


def parse_text(value: object) -> str | None:
    """Texto sin espacios al inicio ni al final. Vacío equivale a nulo."""
    if is_missing(value):
        return None
    _reject_null_character(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


# Lo que admiten los programas de correo. No empieza por un signo: al abrir en Excel un archivo
# con la dirección, «=…» o «+…» sería una fórmula.
_EMAIL = re.compile(r"[a-z0-9_][a-z0-9_%&'*/=?^`{|}~!#$+-]*(?:\.[a-z0-9_%&'*/=?^`{|}~!#$+-]+)*"
                    r"@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:[a-z]{2,}|xn--[a-z0-9-]+)")
MAX_EMAIL_LENGTH, MAX_EMAIL_NAME_LENGTH = 254, 64


def parse_email(value: object) -> str | None:
    """Un correo en minúsculas. El error no lo repite: es un dato personal (D107)."""
    if is_missing(value):
        return None
    text = str(value).strip().lower()
    if (len(text) > MAX_EMAIL_LENGTH or text.find("@") > MAX_EMAIL_NAME_LENGTH
            or not _EMAIL.fullmatch(text)):
        raise ParseError(msg("el correo no está bien escrito"))
    return text


def parse_identifier(value: object) -> str | None:
    """Identificador como texto. Excel puede guardar `17850` como `17850.0`.

    Un identificador numérico con decimales reales (`12345.5`) no tiene sentido
    y se considera un error, en lugar de truncarlo en silencio.
    """
    if is_missing(value):
        return None
    _reject_null_character(value)
    if isinstance(value, bool):
        raise ParseError(msg("{value} no es un identificador válido", value=repr(value)))
    if isinstance(value, numbers.Integral):
        return str(int(value))
    if isinstance(value, numbers.Real):
        if not float(value).is_integer():
            raise ParseError(msg("el identificador {value} tiene decimales", value=str(value)))
        return str(int(value))

    text = str(value).strip()
    if len(text) > MAX_IDENTIFIER_LENGTH:
        raise ParseError(msg("el identificador tiene {length} caracteres y el máximo es {max}",
                             length=len(text), max=MAX_IDENTIFIER_LENGTH))
    match = _NUMERIC_WITH_DECIMALS.fullmatch(text)
    if match:
        whole, decimals = match.groups()
        if decimals.strip("0"):
            raise ParseError(msg("el identificador «{value}» tiene decimales", value=text))
        return whole
    return text


def parse_decimal(
    value: object,
    decimal_separator: str = ".",
    thousands_separator: str | None = None,
) -> Decimal | None:
    """Número exacto como Decimal. Nunca pasa por float al guardar.

    En texto admite formatos habituales en exportaciones: separador de miles
    (`1.234,56`), símbolo de moneda (`12,50 €`), negativos entre paréntesis
    (`(5,00)`) y signo menos al final (`5,00-`). El separador de miles debe
    estar bien colocado: con `.` como separador, `1.5` es un error y no 15. Con
    `,` decimal, un punto que no se ha declarado como separador de miles también.
    """
    if is_missing(value):
        return None
    _reject_null_character(value)
    if isinstance(value, bool):
        raise ParseError(msg("{value} no es un número válido", value=repr(value)))
    if isinstance(value, numbers.Integral):
        return Decimal(int(value))
    if isinstance(value, numbers.Real):
        if not math.isfinite(value):
            raise ParseError(msg("{value} no es un número válido", value=str(value)))
        # repr() da la representación más corta que identifica al float:
        # 2.55 -> "2.55", y no el valor binario 2.54999999999999982...
        return Decimal(repr(float(value)))

    original = str(value).translate(_SPACE_VARIANTS).strip()
    text = original
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()
    text = text.strip(_CURRENCY_SYMBOLS).strip()
    if text.endswith("-"):
        if negative:
            raise ParseError(msg("«{value}» no es un número válido", value=original))
        negative = True
        text = text[:-1].strip()
    # Decimal() acepta guiones bajos, como el código de Python; en un archivo no son un número.
    if (negative and text[:1] in ("-", "+")) or "_" in text:
        raise ParseError(msg("«{value}» no es un número válido", value=original))

    # Un punto que el perfil no espera no se adivina: «1.234» pasaría a ser 1,234.
    if "." in text and "." not in (decimal_separator, thousands_separator):
        raise ParseError(msg("«{value}» tiene un punto y el separador decimal es «{separator}»: "
                             "si separa los miles, indícalo en el perfil",
                             value=original, separator=decimal_separator))
    if thousands_separator and thousands_separator in text:
        integer_part, _, decimals = text.partition(decimal_separator)
        grouping = rf"\d{{1,3}}({re.escape(thousands_separator)}\d{{3}})+"
        if (not re.fullmatch(grouping, integer_part.lstrip("+-"))
                or thousands_separator in decimals):
            raise ParseError(msg("«{value}» tiene el separador de miles mal colocado", value=original))
        text = text.replace(thousands_separator, "")
    if decimal_separator != ".":
        text = text.replace(decimal_separator, ".")

    try:
        number = Decimal(text)
    except InvalidOperation:
        raise ParseError(msg("«{value}» no es un número válido", value=original)) from None
    if not number.is_finite():
        raise ParseError(msg("«{value}» no es un número válido", value=original))
    return -number if negative else number


def parse_local_datetime(
    value: object,
    date_format: str | None = None,
    numeric_dates: NumericDates = None,
) -> datetime | None:
    """Fecha (y hora, si la trae) tal como está en el archivo, sin convertir de zona.

    - Fechas nativas de Excel o Pandas: se usan tal cual.
    - Texto: con `date_format` (formato de strptime) o, si no hay, ISO 8601.
    - Números: solo si el perfil lo indica. Con `numeric_dates="excel_serial"`
      son días desde 30/12/1899 (fechas de Excel sin formato de fecha). Con un
      `date_format` como `%Y%m%d`, 20101201 se lee como texto. Sin ninguna de
      las dos opciones es un error: un número no se adivina como fecha.
    """
    if is_missing(value):
        return None
    _reject_null_character(value)
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time())
    if isinstance(value, bool):
        raise ParseError(msg("{value} no es una fecha reconocible", value=repr(value)))
    if isinstance(value, numbers.Real):
        return _numeric_date(value, date_format, numeric_dates)
    if isinstance(value, str):
        text = value.strip()
        try:
            return (datetime.strptime(text, date_format) if date_format
                    else datetime.fromisoformat(text))
        except ValueError:
            if numeric_dates == "excel_serial" and _PLAIN_NUMBER.fullmatch(text):
                return _from_excel_serial(float(text))
            raise ParseError(msg("«{value}» no es una fecha reconocible", value=text)) from None
    raise ParseError(msg("{value} no es una fecha reconocible", value=repr(value)))


def _numeric_date(value: numbers.Real, date_format: str | None, numeric_dates: NumericDates) -> datetime:
    if numeric_dates == "excel_serial":
        return _from_excel_serial(value)
    if date_format and float(value).is_integer():
        try:
            return datetime.strptime(str(int(value)), date_format)
        except ValueError:
            raise ParseError(msg("{value} no es una fecha con el formato {format}",
                                 value=str(value), format=date_format)) from None
    raise ParseError(msg("{value} es un número y el perfil no indica cómo interpretar fechas "
                         "numéricas", value=str(value)))


def _from_excel_serial(days: numbers.Real) -> datetime:
    if not 1 <= days < _EXCEL_END:      # También falso con NaN.
        raise ParseError(msg("{value} no es una fecha de Excel válida", value=str(days)))
    days = float(days)
    moment = _EXCEL_EPOCH + timedelta(days=days)
    # Las fracciones de día arrastran errores de coma flotante: se redondea al segundo.
    return (moment + timedelta(microseconds=500_000)).replace(microsecond=0)


def parse_time(
    value: object,
    time_format: str | None = None,
    numeric_dates: NumericDates = None,
) -> time | None:
    """Hora de una columna separada de la fecha."""
    if is_missing(value):
        return None
    _reject_null_character(value)
    if isinstance(value, time):
        return value
    if (numeric_dates == "excel_serial" and isinstance(value, numbers.Real)
            and not isinstance(value, bool) and 0 <= value < 1):
        return _from_excel_serial(1 + float(value)).time()
    if isinstance(value, str):
        text = value.strip()
        try:
            return (datetime.strptime(text, time_format).timetz() if time_format
                    else time.fromisoformat(text))
        except ValueError:
            raise ParseError(msg("«{value}» no es una hora reconocible", value=text)) from None
    raise ParseError(msg("{value} no es una hora reconocible", value=repr(value)))


def combine_date_and_time(day: datetime, at: time) -> datetime:
    """Une la fecha de una columna con la hora de otra, y la zona que traiga cualquiera."""
    if day.time() != time():
        raise ParseError(msg("la fecha {date} ya incluye una hora y además hay una columna de hora",
                             date=f"{day:%Y-%m-%d %H:%M}"))
    if (day.tzinfo is not None and at.tzinfo is not None
            and day.utcoffset() != at.utcoffset()):
        raise ParseError(msg("la fecha y la hora traen zonas horarias distintas"))
    return datetime.combine(day.date(), at, tzinfo=at.tzinfo or day.tzinfo)


def to_utc(moment: datetime, tz: ZoneInfo) -> datetime:
    """Convierte a UTC. Si la hora no indica zona, se interpreta en `tz`.

    Si esa hora es ambigua o no existe por un cambio de horario, se lanza
    ParseError en lugar de adivinar. El primer y el último año del calendario tampoco
    valen: son el «sin fecha» de muchos programas, y al cambiar de zona se saldrían de él.
    """
    if moment.year in (date.min.year, date.max.year):
        raise ParseError(msg("el año {year} no es una fecha real: el programa de origen lo usa para "
                             "decir que no hay fecha", year=f"{moment.year:04d}"))
    if moment.tzinfo is None:
        moment = _localize(moment, tz)
    return moment.astimezone(timezone.utc)


def parse_datetime(
    value: object,
    tz: ZoneInfo,
    date_format: str | None = None,
    numeric_dates: NumericDates = None,
) -> datetime | None:
    """Fecha y hora en UTC: parse_local_datetime + to_utc."""
    moment = parse_local_datetime(value, date_format, numeric_dates)
    return None if moment is None else to_utc(moment, tz)


def _localize(naive: datetime, tz: ZoneInfo) -> datetime:
    """Asigna la zona `tz` a una hora local, rechazando horas ambiguas o inexistentes."""
    first = naive.replace(tzinfo=tz, fold=0)
    second = naive.replace(tzinfo=tz, fold=1)

    # Una hora inexistente "salta" al ir a UTC y volver: 01:30 pasa a ser 02:30.
    round_trip = first.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
    if round_trip != naive:
        raise ParseError(msg("la hora {time} no existe en {zone} por el cambio al horario de verano",
                         time=f"{naive:%Y-%m-%d %H:%M}", zone=tz.key))
    # Una hora ambigua existe dos veces, con dos desfases distintos.
    if first.utcoffset() != second.utcoffset():
        raise ParseError(msg("la hora {time} es ambigua en {zone} por el cambio al horario de invierno",
                         time=f"{naive:%Y-%m-%d %H:%M}", zone=tz.key))
    return first
