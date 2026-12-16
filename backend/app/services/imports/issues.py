"""Incidencias de validación (docs/IMPORT_FORMAT.md §2.7)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Level(StrEnum):
    ERROR = "error"        # La fila no se importa.
    WARNING = "warning"    # La fila se importa, pero tiene una limitación.
    INFO = "info"          # Dato agregado sobre la carga, sin fila concreta.


@dataclass(frozen=True, slots=True)
class Issue:
    level: Level
    code: str              # Identificador estable, para filtrar y para los tests.
    message: str           # Texto para el usuario.
    row: int | None = None     # Fila del archivo de origen (la cabecera es la 1).
    field: str | None = None   # Campo canónico afectado.
