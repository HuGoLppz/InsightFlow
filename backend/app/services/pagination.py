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
from decimal import Decimal
from typing import Any, Generic, TypeVar

T = TypeVar("T")


class InvalidCursor(ValueError):
    """El cursor no es de este listado o está dañado. La API responde 422."""

    def __init__(self) -> None:
        super().__init__("el cursor no es válido: pide la primera página sin cursor y "
                         "usa el `next_cursor` que devuelve")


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


def decode_number_cursor(cursor: str, kind: str) -> tuple[Decimal, str]:
    """El de una lista ordenada por una cifra y, en los empates, por un identificador."""
    values = decode_cursor(cursor, kind)
    if len(values) != 2 or not all(isinstance(v, str) for v in values):
        raise InvalidCursor()
    try:
        number = Decimal(values[0])
    except ArithmeticError:
        raise InvalidCursor() from None
    if not number.is_finite():
        raise InvalidCursor()
    return number, values[1]
