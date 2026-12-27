"""Paginación por cursor (etapa E, tarea E7).

Un cursor guarda la clave de orden del último elemento de una página; la
siguiente empieza justo después. A diferencia de `offset`, PostgreSQL no recorre
las filas anteriores, así que una página lejana cuesta lo mismo que la primera,
y un elemento nuevo no desplaza las páginas que ya se han pedido.

El cursor es opaco para el cliente: base64 de un JSON con el tipo de listado y
los valores. No es un secreto ni da acceso a nada; un cursor manipulado solo
cambia dónde empieza la página, siempre dentro de la empresa del acceso.
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, or_
from sqlalchemy.orm import Session

from app.i18n import _

T = TypeVar("T")


class InvalidCursor(ValueError):
    """El cursor no es de este listado o está dañado. La API responde 422."""

    def __init__(self) -> None:
        super().__init__(_("el cursor no es válido: pide la primera página sin cursor y "
                           "usa el `next_cursor` que devuelve"))


@dataclass(frozen=True)
class Page(Generic[T]):
    items: list[T]
    next_cursor: str | None     # None si no hay más páginas.


def encode_cursor(kind: str, values: list[Any]) -> str:
    raw = json.dumps({"k": kind, "v": values}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str, kind: str) -> list[Any]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        data = json.loads(raw)
    except (binascii.Error, ValueError, UnicodeDecodeError):
        raise InvalidCursor() from None
    if not isinstance(data, dict) or data.get("k") != kind or not isinstance(data.get("v"), list):
        raise InvalidCursor()
    return data["v"]


class Direction(StrEnum):
    """Sentido del orden de una lista (T55)."""
    ASC = "asc"
    DESC = "desc"


def _number(text: str) -> Decimal:
    number = Decimal(text)
    if not number.is_finite():
        raise ArithmeticError
    return number


# Cómo se recupera del cursor cada tipo de columna.
_PARSERS = {"number": _number, "text": str, "date": date.fromisoformat,
            "datetime": datetime.fromisoformat}


def _decode_sort_cursor(cursor: str, kind: str, type_: str) -> tuple[Any, str]:
    values = decode_cursor(cursor, kind)
    if (len(values) != 2 or not isinstance(values[1], str)
            or not (values[0] is None or isinstance(values[0], str))):
        raise InvalidCursor()
    try:
        return (None if values[0] is None else _PARSERS[type_](values[0])), values[1]
    except (ArithmeticError, ValueError):
        raise InvalidCursor() from None


def sorted_page(session: Session, query: Select, *, value, key, type_: str, direction: Direction,
                limit: int, after: str | None, kind: str) -> tuple[list, str | None]:
    """Una página de `query` ordenada por `value` y, en los empates, por `key` de menor a mayor.

    `key` no se repite ni es nulo. Las filas sin `value` van siempre al final, en los dos
    sentidos. `type_` es el de `value`: «number», «text», «date» o «datetime». `kind` distingue
    el listado; el sentido se le añade aquí, para que un cursor no sirva en el otro.
    """
    kind = f"{kind}:{direction.value}"
    ascending = direction is Direction.ASC
    query = (query.add_columns(value.label("sort_value"), key.label("sort_key"))
             .order_by(value.is_(None), value.asc() if ascending else value.desc(), key)
             .limit(limit + 1))
    if after is not None:
        last, last_key = _decode_sort_cursor(after, kind, type_)
        if last is None:
            query = query.where(value.is_(None), key > last_key)
        else:
            query = query.where(or_(value.is_(None), value > last if ascending else value < last,
                                    (value == last) & (key > last_key)))
    rows = session.execute(query).all()
    more, rows = len(rows) > limit, rows[:limit]
    if not more:
        return rows, None
    last = rows[-1].sort_value
    if isinstance(last, date):                       # También las fechas con hora.
        last = last.isoformat()
    return rows, encode_cursor(kind, [None if last is None else str(last), rows[-1].sort_key])
