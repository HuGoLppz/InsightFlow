"""Borrado en segundo plano de las cargas revertidas o descartadas (etapa E, tarea E4).

Revertir o descartar solo cambia el estado de la carga, en la petición del
usuario: es inmediato, y sus líneas dejan de contar en ese momento porque solo
cuentan las cargas confirmadas. Después, el trabajador borra las líneas por
bloques, cada uno en una transacción corta, y al final el archivo original. La
carga queda marcada con `purged_at`, y conserva su resumen y sus incidencias como
historial (InsightFlow.md §6.7).

Varios trabajadores a la vez no borran la misma carga: FOR UPDATE SKIP LOCKED,
como en la cola de importaciones.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import BatchStatus, ImportBatch, SalesLine
from app.services.imports.persistence import remove_original
from app.services.storage import Storage

PURGE_CHUNK_ROWS = 50_000
UNDONE = (BatchStatus.REVERTED, BatchStatus.DISCARDED)

logger = logging.getLogger(__name__)


def purge_next(session: Session, *, storage: Storage | Path,
               chunk_rows: int = PURGE_CHUNK_ROWS) -> uuid.UUID | None:
    """Borra un bloque de líneas de la carga pendiente más antigua. Hace commit.

    Devuelve el id de la carga, o None si no queda nada por borrar. Cuando la carga
    se queda sin líneas, borra su archivo original y la marca como terminada.
    """
    batch = session.scalars(
        select(ImportBatch)
        .where(ImportBatch.status.in_(UNDONE), ImportBatch.purged_at.is_(None))
        .order_by(ImportBatch.created_at, ImportBatch.id)
        .limit(1)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)).first()
    if batch is None:
        session.commit()
        return None

    chunk = (select(SalesLine.id)
             .where(SalesLine.import_batch_id == batch.id,
                    SalesLine.company_id == batch.company_id)
             .limit(chunk_rows))
    deleted = session.execute(
        delete(SalesLine).where(SalesLine.id.in_(chunk.scalar_subquery()))).rowcount
    finished = deleted < chunk_rows
    if finished:
        batch.purged_at = func.now()
    batch_id, action = batch.id, ("revertida" if batch.status is BatchStatus.REVERTED
                                  else "descartada")
    session.commit()

    if finished:
        # Después del commit: las filas se recuperan con un rollback, un archivo no.
        remove_original(storage, batch, action)
    logger.info("Carga %s %s: %s líneas borradas%s", batch_id, action, deleted,
                ", terminada" if finished else "",
                extra={"batch_id": batch_id, "lines_deleted": deleted, "purged": finished})
    return batch_id


def purge_all(session: Session, *, storage: Storage | Path,
              chunk_rows: int = PURGE_CHUNK_ROWS) -> int:
    """Termina todo el borrado pendiente. Para scripts y tests; devuelve los bloques hechos."""
    done = 0
    while purge_next(session, storage=storage, chunk_rows=chunk_rows) is not None:
        done += 1
    return done
