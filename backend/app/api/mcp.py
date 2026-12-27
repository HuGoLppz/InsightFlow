"""Servidor MCP de solo lectura: las cifras de una empresa, para un asistente de IA (D109, T56).

MCP (Model Context Protocol) es como Claude, ChatGPT y otros hablan con programas externos. Aquí
está lo mínimo de su transporte «Streamable HTTP», sin sesiones: cada mensaje JSON-RPC es un POST
y su respuesta, un JSON. Habla las dos épocas del protocolo, porque hay clientes de las dos:

- **2026-07-28,** la vigente: cada petición dice su versión en `_meta` y en las cabeceras.
- **2025-06-18 y 2025-11-25:** empiezan con `initialize`.

La clave va en `Authorization` y dice de qué empresa se trata. Qué se puede preguntar está en
app/api/assistant_tools.py.
"""

import base64
import binascii
import json
from dataclasses import dataclass
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from app.i18n import _
from app import i18n
from app.api import assistant_tools
from app.api.assistant_tools import Context
from app.api.deps import SessionDep
from app.core.config import get_settings
from app.db.tenancy import enter_company
from app.models import User
from app.services import assistant_keys

router = APIRouter(tags=["asistente de IA"])

REQUESTS_PER_MINUTE = 60        # Por clave, en cada proceso de la API.
MAX_BODY_BYTES = 64 * 1024      # Una pregunta son unos cientos de bytes.

CURRENT = "2026-07-28"
WITH_HANDSHAKE = ("2025-11-25", "2025-06-18")
SERVER = {"name": "InsightFlow", "version": "1.0.0"}
CAPABILITIES = {"tools": {}}
# Las herramientas dependen de la clave: no se comparten entre clientes.
CACHE = {"ttlMs": 5 * 60 * 1000, "cacheScope": "private"}

_META = "io.modelcontextprotocol/"
PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32700, -32600, -32601, -32602
HEADER_MISMATCH, UNSUPPORTED_VERSION = -32020, -32022


class RpcError(Exception):
    """Un error del protocolo: la petición está mal hecha."""

    def __init__(self, code: int, message: str, *, http: int = status.HTTP_400_BAD_REQUEST,
                 data: dict | None = None) -> None:
        super().__init__(message)
        self.code, self.message, self.http, self.data = code, message, http, data


def _error(exc: RpcError, request_id: Any = None) -> JSONResponse:
    error = {"code": exc.code, "message": exc.message}
    if exc.data is not None:
        error["data"] = exc.data
    body = {"jsonrpc": "2.0", "error": error}
    if request_id is not None:
        body["id"] = request_id
    return JSONResponse(body, status_code=exc.http)


# --- Quién pregunta ---------------------------------------------------------------

def _check_origin(request: Request) -> None:
    """La especificación lo exige: que otra página web no pueda usar el navegador de alguien para
    llegar aquí. Los asistentes no son páginas y no mandan `Origin`."""
    origin = request.headers.get("origin")
    own = urlsplit(get_settings().app_url)
    if origin is not None and origin.lower() != f"{own.scheme}://{own.netloc}".lower():
        raise HTTPException(status.HTTP_403_FORBIDDEN, _("Origen no permitido."))


def get_assistant(request: Request, session: SessionDep) -> Context:
    _check_origin(request)
    scheme, _space, token = request.headers.get("authorization", "").partition(" ")
    try:
        if scheme.lower() != "bearer":
            raise assistant_keys.InvalidAssistantKey()
        access, key = assistant_keys.authenticate(session, token.strip())
    except assistant_keys.InvalidAssistantKey as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc),
                            headers={"WWW-Authenticate": "Bearer"}) from None   # i18n: no
    # D119: desde aquí se responde en el idioma de quien creó la clave.
    i18n.adopt(session.get(User, access.user_id).language)
    throttle = request.app.state.assistant_throttle
    if not throttle.claim(str(key.id)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            _("Demasiadas preguntas seguidas con esta clave. Espera un minuto."),
                            headers={"Retry-After": str(throttle.retry_after(str(key.id)))})
    context = Context(session, access, include_customers=key.include_customers,
                      secret=key.token_hash)
    enter_company(session, access.company_id)       # Segunda barrera, como con una sesión (E11).
    return context


async def get_body(request: Request) -> bytes:
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, _("La petición es demasiado grande."))
    return body


# --- El protocolo -----------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class Message:
    id: str | int | None        # None: es un aviso, que no lleva respuesta.
    method: str
    params: dict


def _read(body: bytes) -> Message:
    try:
        data = json.loads(body)
        json.dumps(data, ensure_ascii=False).encode()       # Sin medios caracteres sueltos.
    except (ValueError, RecursionError):
        raise RpcError(PARSE_ERROR, _("La petición no es un JSON válido.")) from None
    if not isinstance(data, dict) or data.get("jsonrpc") != "2.0" or not isinstance(
            data.get("method"), str):
        raise RpcError(INVALID_REQUEST, _("No es una petición JSON-RPC 2.0: va una por POST."))
    request_id = data.get("id")
    if "id" in data and (isinstance(request_id, bool) or not isinstance(request_id, str | int)):
        raise RpcError(INVALID_REQUEST, _("El identificador tiene que ser un texto o un entero."))
    params = data.get("params", {})
    if not isinstance(params, dict):
        raise RpcError(INVALID_PARAMS, _("«params» tiene que ser un objeto."))
    return Message(request_id, data["method"], params)


def _is_current(message: Message, headers) -> bool:
    """Si la petición es de la versión vigente; si no, es de las que empiezan con `initialize`."""
    meta = message.params.get("_meta")
    return (isinstance(meta, dict) and f"{_META}protocolVersion" in meta
            or headers.get("mcp-protocol-version") == CURRENT or message.method == "server/discover")


def _unsupported(asked: Any) -> RpcError:
    return RpcError(UNSUPPORTED_VERSION, "Unsupported protocol version",   # i18n: no (del protocolo)
                    data={"supported": [CURRENT, *WITH_HANDSHAKE], "requested": asked})


def _check_current(message: Message, headers) -> None:
    """Lo que la versión vigente exige en cada petición, y que cabeceras y cuerpo digan lo mismo."""
    meta = message.params.get("_meta")
    version = meta.get(f"{_META}protocolVersion") if isinstance(meta, dict) else None
    if not isinstance(version, str) or not isinstance(meta.get(f"{_META}clientCapabilities"), dict):
        raise RpcError(INVALID_PARAMS, _("Faltan {meta}protocolVersion o {meta}clientCapabilities en "
                                        "«_meta».", meta=_META))
    expected = {"MCP-Protocol-Version": version, "Mcp-Method": message.method}
    if message.method == "tools/call":
        expected["Mcp-Name"] = message.params.get("name")
    for name, value in expected.items():
        sent = headers.get(name)
        if name == "Mcp-Name":
            sent = _decoded(sent)
        if sent is None or sent != value:
            raise RpcError(HEADER_MISMATCH, f"Header mismatch: {name}")
    if version != CURRENT:
        raise _unsupported(version)


def _decoded(value: str | None) -> str | None:
    """Una cabecera con lo que no es ASCII viaja como «=?base64?…?=»."""
    if value is None or not (value.startswith("=?base64?") and value.endswith("?=")):
        return value
    try:
        return base64.b64decode(value[len("=?base64?"):-2], validate=True).decode()
    except (binascii.Error, ValueError):
        return None


def _initialize(message: Message) -> dict:
    asked = message.params.get("protocolVersion")
    return {"protocolVersion": asked if asked in WITH_HANDSHAKE else WITH_HANDSHAKE[0],
            "capabilities": CAPABILITIES, "serverInfo": SERVER,
            "instructions": _(assistant_tools.INSTRUCTIONS)}


def _call(context: Context, params: dict) -> dict:
    name, arguments = params.get("name"), params.get("arguments", {})
    if not isinstance(name, str) or not isinstance(arguments, dict):
        raise RpcError(INVALID_PARAMS, _("Faltan el nombre de la herramienta o sus argumentos."))
    found = next((tool for tool in assistant_tools.available(context) if tool.name == name), None)
    if found is None:
        raise RpcError(INVALID_PARAMS, _("Unknown tool: esa herramienta no existe o esta clave no la "
                                       "incluye."))
    text, failed = assistant_tools.call(found, context, arguments)
    return {"content": [{"type": "text", "text": text}], "isError": failed}


def _answer(message: Message, context: Context, *, current: bool) -> dict:
    method = message.method
    if method == "tools/list":
        result = {"tools": [tool.described() for tool in assistant_tools.available(context)]}
        return result | CACHE if current else result
    if method == "tools/call":
        return _call(context, message.params)
    if current and method == "server/discover":
        return {"supportedVersions": [CURRENT, *WITH_HANDSHAKE], "capabilities": CAPABILITIES,
                "instructions": _(assistant_tools.INSTRUCTIONS)} | CACHE
    if not current and method == "initialize":
        return _initialize(message)
    if not current and method == "ping":
        return {}
    raise RpcError(METHOD_NOT_FOUND, "Method not found",    # i18n: no (del protocolo)
                   http=status.HTTP_404_NOT_FOUND)


@router.post("/mcp", response_class=JSONResponse)
def ask(request: Request, context: Annotated[Context, Depends(get_assistant)],
        body: Annotated[bytes, Depends(get_body)]):
    """Un mensaje MCP de un asistente, con su clave en `Authorization` (D109). Solo lee."""
    message, current = None, True
    try:
        message = _read(body)
        if message.id is None:
            return Response(status_code=status.HTTP_202_ACCEPTED)
        current = _is_current(message, request.headers)
        if current:
            _check_current(message, request.headers)
        else:
            version = request.headers.get("mcp-protocol-version")
            if message.method != "initialize" and version not in (None, *WITH_HANDSHAKE):
                raise _unsupported(version)
        result = _answer(message, context, current=current)
    except RpcError as exc:
        # En las versiones de antes, un 404 decía «la sesión ha acabado»: sus errores van con 200.
        if not current and exc.code in (METHOD_NOT_FOUND, INVALID_PARAMS):
            exc.http = status.HTTP_200_OK
        return _error(exc, message.id if message else None)
    if current:
        result = {"resultType": "complete", "_meta": {f"{_META}serverInfo": SERVER}} | result
    return JSONResponse({"jsonrpc": "2.0", "id": message.id, "result": result})
