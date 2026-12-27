"""Códigos de un solo uso por tiempo: TOTP, RFC 6238 (D95, T54).

Los de Google Authenticator y las demás aplicaciones: 6 cifras que cambian cada 30
segundos, sacadas con HMAC-SHA-1 de un secreto que solo tienen el móvil y el servidor.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime
from urllib.parse import quote, urlencode

PERIOD_S = 30
DIGITS = 6
SECRET_BYTES = 20       # Los de SHA-1, lo que recomienda la RFC 4226.
DRIFT = 1               # Tramos de margen, antes y después: el reloj del móvil no va exacto.
ISSUER = "InsightFlow"


def new_secret() -> bytes:
    return secrets.token_bytes(SECRET_BYTES)


def step_at(when: datetime) -> int:
    """El tramo de 30 segundos en el que cae un momento."""
    return int(when.timestamp()) // PERIOD_S


def code(secret: bytes, step: int, *, digits: int = DIGITS) -> str:
    mac = hmac.digest(secret, step.to_bytes(8, "big"), hashlib.sha1)
    offset = mac[-1] & 0x0F
    number = int.from_bytes(mac[offset:offset + 4], "big") & 0x7FFF_FFFF
    return str(number % 10 ** digits).zfill(digits)


def looks_like_a_code(text: str) -> bool:
    return len(text) == DIGITS and text.isascii() and text.isdigit()


def matching_step(secret: bytes, given: str, now: datetime) -> int | None:
    """El tramo al que corresponde el código, o None si no vale ahora."""
    if not looks_like_a_code(given):
        return None
    current = step_at(now)
    for step in range(current + DRIFT, max(current - DRIFT, 0) - 1, -1):
        if hmac.compare_digest(code(secret, step), given):
            return step
    return None


def readable(secret: bytes) -> str:
    """El secreto como se escribe a mano en la aplicación, si no se puede leer el QR."""
    return base64.b32encode(secret).decode()


def uri(secret: bytes, *, account: str) -> str:
    """Lo que lleva el código QR."""
    query = urlencode({"secret": readable(secret), "issuer": ISSUER, "algorithm": "SHA1",
                       "digits": DIGITS, "period": PERIOD_S})
    return f"otpauth://totp/{ISSUER}:{quote(account, safe='')}?{query}"
