"""Límite del tamaño de las peticiones (etapa E, tarea E8).

FastAPI recibe un formulario con archivo entero, a un archivo temporal, antes de
llamar al endpoint: el límite de D16 se comprobaba tarde, cuando el servidor ya
había recibido y guardado todo lo enviado. Este middleware lo corta antes:

- Si la cabecera Content-Length ya supera el límite, responde 413 sin leer nada.
- Si no la trae (envío por trozos), cuenta lo recibido y corta en cuanto se pasa.

El límite es el de los archivos más un margen para el resto del formulario. El
endpoint de subida sigue comprobando el tamaño exacto del archivo.
"""

from __future__ import annotations

import json
from decimal import Decimal

from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.i18n import _, number


class BodyTooLarge(HTTPException):
    """La petición supera el límite. Es una HTTPException para que FastAPI la deje
    pasar tal cual mientras lee el formulario, en vez de convertirla en un 400."""

    def __init__(self, max_bytes: int) -> None:
        super().__init__(413, _("la petición supera el tamaño máximo permitido ({size})",
                                size=_human(max_bytes)))


class BodySizeLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None:
            try:
                length = int(declared)
                if length < 0:
                    raise ValueError
            except ValueError:
                await _respond(send, 400, _("la cabecera Content-Length no es válida"))
                return
            if length > self.max_bytes:
                await _respond(send, 413, BodyTooLarge(self.max_bytes).detail)
                return

        received = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise BodyTooLarge(self.max_bytes)
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except BodyTooLarge as exc:
            if response_started:
                raise
            await _respond(send, 413, exc.detail)


async def _respond(send: Send, status_code: int, detail: str) -> None:
    body = json.dumps({"detail": detail}, ensure_ascii=False).encode()
    await send({"type": "http.response.start", "status": status_code,
                "headers": [(b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode()),
                            (b"connection", b"close")]})
    await send({"type": "http.response.body", "body": body})


def _human(size: int) -> str:
    if size >= 1024 * 1024:
        return f"{number(Decimal(size) / (1024 * 1024), 1)} MB"
    return f"{size} bytes"


class NoStoreMiddleware:
    """Ninguna respuesta de la API se guarda en el navegador ni por el camino (D117): llevan
    cifras y datos de la empresa. Las que ya dicen otra cosa, se respetan."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_no_store(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                if not any(name.lower() == b"cache-control" for name, _ in headers):
                    message["headers"] = [*headers, (b"cache-control", b"no-store")]
            await send(message)

        await self.app(scope, receive, send_no_store)
