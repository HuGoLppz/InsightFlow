"""Identificador y registro de cada petición (etapa E, tarea E1).

Middleware ASGI puro (sin BaseHTTPMiddleware, que copia la respuesta):
- Pone a cada petición un `X-Request-ID`. Si lo trae del proxy y es seguro, lo
  conserva, para poder seguir una petición de punta a punta.
- Registra método, ruta (sin la consulta, que puede llevar datos), código de
  respuesta y duración. Un 5xx se registra como error.
"""

from __future__ import annotations

import logging
import re
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_var
from app.services.error_mail import ErrorReporter

logger = logging.getLogger("insightflow.request")

SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")


class RequestLogMiddleware:
    def __init__(self, app: ASGIApp, reporter: ErrorReporter | None = None) -> None:
        self.app, self.reporter = app, reporter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        request_id = incoming if SAFE_REQUEST_ID.fullmatch(incoming) else str(uuid.uuid4())
        status_code = 500
        started = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        token = request_id_var.set(request_id)
        try:
            await self.app(scope, receive, send_with_id)
        except Exception as error:
            status_code = 500
            if self.reporter:           # D148. La ruta de la aplicación, sin identificadores.
                route = getattr(scope.get("route"), "path", "una ruta")    # i18n: no
                self.reporter.report(error, where=f"{scope['method']} {route}", reference=request_id)
            raise
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            logger.log(logging.ERROR if status_code >= 500 else logging.INFO,
                       "%s %s -> %s en %s ms", scope["method"], scope["path"], status_code,
                       duration_ms,
                       extra={"method": scope["method"], "path": scope["path"],
                              "status_code": status_code, "duration_ms": duration_ms,
                              "request_id": request_id})
            request_id_var.reset(token)
