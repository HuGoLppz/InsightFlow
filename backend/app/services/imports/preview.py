"""Probar un perfil con las primeras filas de un archivo, sin guardar nada.

Es el paso «Prueba» del asistente (InsightFlow.md §6.2, punto 5): antes de guardar
un perfil nuevo o corregido, el usuario ve cómo quedan las primeras filas.

Usa el mismo motor que la importación (`stream_import`), como si el archivo
terminara tras esas filas. Por eso lo que depende de todo el archivo solo mira
esas filas: los identificadores de línea repetidos, los posibles duplicados y las
cancelaciones sin venta previa. La validación de todo el archivo la hace la
importación, que se revisa antes de confirmarla.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import islice
from pathlib import Path

from app.services.imports.canonical import CanonicalLine
from app.services.imports.issues import Issue
from app.services.imports.pipeline import ImportSummary, run_import
from app.services.imports.profile import ImportProfile
from app.services.imports.source import open_source

PREVIEW_ROWS = 50


@dataclass
class Preview:
    lines: list[CanonicalLine]
    issues: list[Issue]
    summary: ImportSummary
    complete: bool          # False: el archivo tiene más filas que las de la vista previa.


def preview_import(path: Path | str, profile: ImportProfile, *, rows: int = PREVIEW_ROWS) -> Preview:
    path = Path(path)
    result = run_import(path, profile, stop_after=rows)
    with open_source(path, profile) as source:
        complete = sum(1 for _ in islice(source.rows, rows + 1)) <= rows
    return Preview(lines=result.lines, issues=result.issues, summary=result.summary,
                   complete=complete)
