"""Guardar una importación como carga (tarea 2.3).

    comprobar tamaño -> importar (pipeline) -> comprobar filas -> crear la carga
                     -> copiar el archivo original -> insertar las líneas -> commit

Todo o nada: si algo falla, no queda ni la carga, ni sus líneas, ni la copia del
archivo. Decisiones D15 (archivo original), D16 (límites) y D17 (filas válidas).

Esta función no comprueba permisos: quien la llama tiene que haber comprobado
antes que el usuario puede importar en esa empresa (D14).
"""

from __future__ import annotations

import dataclasses
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models import ImportBatch, SalesLine
from app.services.imports.canonical import CanonicalLine
from app.services.imports.pipeline import ImportResult, ImportSummary, run_import
from app.services.imports.profile import ImportProfile

# D16
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_ROWS = 1_000_000

_CANONICAL_FIELDS = [f.name for f in dataclasses.fields(CanonicalLine)]


class ImportRejected(Exception):
    """La importación no se guarda: supera un límite o no tiene ninguna fila válida."""


@dataclass(frozen=True)
class SavedImport:
    batch: ImportBatch
    result: ImportResult


def save_import(
    session: Session,
    *,
    company_id: uuid.UUID,
    path: Path | str,
    profile: ImportProfile,
    storage_dir: Path,
    profile_id: uuid.UUID | None = None,
    created_by: uuid.UUID | None = None,
    original_filename: str | None = None,
    max_bytes: int = MAX_FILE_BYTES,
    max_rows: int = MAX_ROWS,
) -> SavedImport:
    """Importa `path` con `profile` y lo guarda como una carga de `company_id`.

    `profile_id` es el perfil guardado en import_profiles, si el perfil viene de
    ahí; los perfiles incluidos en el código no tienen fila. Hace commit.
    """
    path = Path(path)
    size = path.stat().st_size
    if size > max_bytes:
        raise ImportRejected(f"el archivo supera el tamaño máximo: {_megabytes(size)} "
                             f"de {_megabytes(max_bytes)} permitidos")

    result = run_import(path, profile)
    summary = result.summary
    if summary.rows_read > max_rows:
        raise ImportRejected(f"el archivo tiene {summary.rows_read:,} filas; "
                             f"el máximo es {max_rows:,}".replace(",", "."))
    if not result.lines:
        raise ImportRejected("el archivo no tiene ninguna fila válida: no se ha guardado nada. "
                             "Revisa los errores del informe")

    batch_dir: Path | None = None
    try:
        batch = ImportBatch(
            company_id=company_id,
            profile_id=profile_id,
            profile_snapshot=profile.model_dump(mode="json"),
            source_filename=original_filename or path.name,
            source_sha256=summary.file_sha256,
            source_size_bytes=size,
            summary=summary_to_json(summary),
            created_by=created_by,
        )
        session.add(batch)
        session.flush()     # Asigna batch.id, que hace falta para la carpeta y las líneas.

        batch_dir = storage_dir / str(company_id) / str(batch.id)
        batch_dir.mkdir(parents=True)
        # Nombre fijo: el nombre del usuario se guarda en la carga, nunca se usa como ruta.
        shutil.copyfile(path, batch_dir / f"original{path.suffix.lower()}")

        _insert_lines(session, batch, result.lines)
        session.commit()
    except BaseException:
        session.rollback()
        if batch_dir is not None:
            shutil.rmtree(batch_dir, ignore_errors=True)
        raise

    return SavedImport(batch=batch, result=result)


_COPY_COLUMNS = ["company_id", "import_batch_id", *_CANONICAL_FIELDS]
_COPY_SQL = f"COPY {SalesLine.__tablename__} ({', '.join(_COPY_COLUMNS)}) FROM STDIN"


def _insert_lines(session: Session, batch: ImportBatch, lines: list[CanonicalLine]) -> None:
    """Inserta las líneas con COPY, la vía de PostgreSQL para cargas masivas (decisión T6).

    Usa la misma conexión y la misma transacción que la sesión: si algo falla
    después, el rollback también deshace estas filas. Las restricciones de la
    tabla se comprueban igual que con INSERT.
    """
    driver_connection = session.connection().connection.driver_connection
    with driver_connection.cursor() as cursor, cursor.copy(_COPY_SQL) as copy:
        for line in lines:
            copy.write_row((batch.company_id, batch.id,
                            *(_plain(getattr(line, name)) for name in _CANONICAL_FIELDS)))


def _plain(value: Any) -> Any:
    # Los enums se escriben por su valor, como los guarda el ORM.
    return value.value if isinstance(value, Enum) else value


def summary_to_json(summary: ImportSummary) -> dict[str, Any]:
    """El resumen en JSON. Los importes van como texto para no perder precisión."""
    return _to_json(dataclasses.asdict(summary))


def _to_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(_to_json(k)): _to_json(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_to_json(v) for v in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _megabytes(size: int) -> str:
    return f"{size / (1024 * 1024):.1f} MB".replace(".", ",")
