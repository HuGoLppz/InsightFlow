"""Registros de la aplicación (etapa E, tarea E1).

Cada registro lleva su contexto como campos aparte (empresa, carga, duración…),
no mezclado en el texto, para poder buscar y agregar por ellos:

- `LOG_FORMAT=json` (al desplegar): una línea JSON por registro.
- `LOG_FORMAT=text` (por defecto, en desarrollo): texto legible con el contexto
  al final como `clave=valor`.

Los registros de una petición llevan además su `request_id` (app/api/observability.py).
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone

# Identificador de la petición en curso, para añadirlo a todos sus registros.
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Atributos que trae cualquier LogRecord: lo demás es contexto añadido con `extra`.
_STANDARD = set(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {"message", "asctime"}


def context_of(record: logging.LogRecord) -> dict:
    return {key: value for key, value in vars(record).items()
            if key not in _STANDARD and not key.startswith("_")}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {
            "time": datetime.fromtimestamp(record.created, timezone.utc)
                    .isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            **context_of(record),
        }
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        return json.dumps(data, default=str, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)s %(name)s %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        context = " ".join(f"{key}={value}" for key, value in context_of(record).items())
        return f"{text} [{context}]" if context else text


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        request_id = request_id_var.get()
        if request_id is not None and not hasattr(record, "request_id"):
            record.request_id = request_id
        return True


def configure_logging(*, level: str = "INFO", fmt: str = "text") -> None:
    """Configura la salida de registros. Se puede llamar varias veces sin duplicarla."""
    root = logging.getLogger()
    for handler in [h for h in root.handlers if getattr(h, "insightflow", False)]:
        root.removeHandler(handler)
    handler = logging.StreamHandler(sys.stderr)
    handler.insightflow = True
    handler.setFormatter(JsonFormatter() if fmt == "json" else TextFormatter())
    handler.addFilter(RequestIdFilter())
    root.addHandler(handler)
    root.setLevel(level)
