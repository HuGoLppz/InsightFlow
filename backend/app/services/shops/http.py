"""Peticiones a la tienda de un cliente, a la dirección que él ha escrito.

Esa dirección no es de fiar: sin cuidado, serviría para que el servidor pidiera cosas a su propia
red. Por eso solo HTTPS por el puerto 443, nunca a una IP que no sea pública, conectando a la
misma IP que se ha comprobado (el nombre no se vuelve a resolver) y sin seguir redirecciones.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import re
import socket
import ssl
from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from urllib.parse import quote, urlsplit

from app.i18n import _

TIMEOUT_S = 30
MAX_BYTES = 30 * 1024 * 1024
USER_AGENT = "InsightFlow"
_HOST = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]([a-z0-9-]{0,61}[a-z0-9])", re.A)


class Problem(StrEnum):
    """Por qué no se han podido traer los pedidos. El texto lo pone la pantalla."""
    CREDENTIALS = "credentials"         # La tienda no acepta la clave, o no le deja ver pedidos.
    NOT_FOUND = "not_found"             # Ahí no está la tienda, o no tiene la API activada.
    UNREACHABLE = "unreachable"         # No responde, o su certificado no vale.
    BUSY = "busy"                       # Pide que se espere.
    UNEXPECTED = "unexpected"           # Responde algo que no se entiende.
    NO_PERMISSION = "no_permission"     # Quien la conectó ya no puede importar.


class ShopError(Exception):
    def __init__(self, problem: Problem) -> None:
        super().__init__(problem.value)
        self.problem = problem


@dataclass(frozen=True, slots=True)
class Reply:
    status: int
    body: Any


def clean_address(written: str) -> str:
    """«https://Tienda.com/blog/» -> «tienda.com/blog». ValueError si no puede ser una tienda."""
    text = written.strip()
    parts = urlsplit(text if "://" in text else f"https://{text}")
    try:
        port = parts.port
    except ValueError:
        port = -1
    host = _idna(parts.hostname or "")
    if parts.scheme != "https":
        raise ValueError(_("la dirección de la tienda tiene que empezar por https://"))
    if not _HOST.fullmatch(host) or port not in (None, 443) or parts.username or parts.query or parts.fragment:
        raise ValueError(_("escribe solo la dirección de la tienda, como https://mitienda.com"))
    return host + quote(parts.path.rstrip("/"), safe="/%-._~")


def _idna(host: str) -> str:
    try:
        return host.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError:
        return ""


def public_ip(host: str) -> str:
    """Una IP de la tienda. Si alguna de las suyas no es pública, ninguna vale."""
    try:
        found = {info[4][0] for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError:
        raise ShopError(Problem.UNREACHABLE) from None
    addresses = [ipaddress.ip_address(ip.split("%")[0]) for ip in found]
    if not addresses or not all(_is_public(ip) for ip in addresses):
        raise ShopError(Problem.UNREACHABLE)
    return str(min(addresses, key=lambda ip: (ip.version, int(ip))))


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    inner = getattr(ip, "ipv4_mapped", None) or getattr(ip, "sixtofour", None)
    return ip.is_global and not ip.is_multicast and (inner is None or _is_public(inner))


class _Connection(http.client.HTTPSConnection):
    """Conecta a la IP comprobada, y comprueba el certificado con el nombre de la tienda."""

    def __init__(self, host: str) -> None:
        context = ssl.create_default_context()
        super().__init__(host, 443, timeout=TIMEOUT_S, context=context)
        self._tls = context

    def connect(self) -> None:
        plain = socket.create_connection((public_ip(self.host), 443), TIMEOUT_S)
        self.sock = self._tls.wrap_socket(plain, server_hostname=self.host)


def send(address: str, path: str, *, method: str = "GET", headers: dict[str, str] | None = None,
         body: bytes | None = None) -> Reply:
    """La respuesta, ya leída como JSON. Cualquier fallo sale como ShopError."""
    host, _slash, base = address.partition("/")
    connection = _Connection(host)
    try:
        connection.request(method, f"/{base}{path}" if base else path, body=body, headers={
            "User-Agent": USER_AGENT, "Accept": "application/json"} | (headers or {}))    # i18n: no
        response = connection.getresponse()
        content = response.read(MAX_BYTES + 1)
    except (OSError, http.client.HTTPException):
        raise ShopError(Problem.UNREACHABLE) from None
    finally:
        connection.close()
    _check(response.status)
    if len(content) > MAX_BYTES:
        raise ShopError(Problem.UNEXPECTED)
    try:
        return Reply(response.status, json.loads(content))
    except ValueError:
        raise ShopError(Problem.UNEXPECTED) from None


def _check(status: int) -> None:
    if status in (401, 403):
        raise ShopError(Problem.CREDENTIALS)
    if status in (404, 410) or 300 <= status < 400:
        raise ShopError(Problem.NOT_FOUND)
    if status == 429:
        raise ShopError(Problem.BUSY)
    if status >= 500:
        raise ShopError(Problem.UNREACHABLE)
    if status != 200:
        raise ShopError(Problem.UNEXPECTED)
