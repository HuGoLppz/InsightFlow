"""Borrado en segundo plano de las cargas revertidas o descartadas (etapa E, tarea E4).

Revertir o descartar solo cambia el estado de la carga, en la petición del
usuario: es inmediato, y sus líneas dejan de contar en ese momento porque solo
cuentan las cargas confirmadas. Después, el trabajador borra las líneas por
bloques, cada uno en una transacción corta, y al final el archivo original. Solo
entonces la carga queda marcada con `purged_at`; si el archivo no se puede borrar,
sigue pendiente y se reintenta. Conserva su resumen y sus incidencias como
historial (InsightFlow.md §6.7).

Varios trabajadores a la vez no borran la misma carga: FOR UPDATE SKIP LOCKED,
como en la cola de importaciones.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import BatchStatus, ImportBatch, ImportedLine
from app.services.imports.persistence import remove_original
from app.services.storage import Storage

PURGE_CHUNK_ROWS = 50_000
UNDONE = (BatchStatus.REVERTED, BatchStatus.DISCARDED)

# Si un archivo no se puede borrar (disco o S3), cuánto se espera para reintentarlo.
RETRY_AFTER = timedelta(minutes=5)
# Cuándo reintentar cada carga. En memoria de este proceso: al reiniciarlo se prueba otra vez.
_retry_at: dict[uuid.UUID, datetime] = {}

logger = logging.getLogger(__name__)


def purge_next(session: Session, *, storage: Storage | Path,
               chunk_rows: int = PURGE_CHUNK_ROWS, now: datetime | None = None) -> uuid.UUID | None:
    """Borra un bloque de líneas de la carga pendiente más antigua. Hace commit.

    Devuelve el id de la carga, o None si no queda nada por borrar. Cuando la carga
    se queda sin líneas, borra su archivo original y la marca como terminada. Si el
    archivo no se puede borrar, la deja pendiente y pasa a las demás durante RETRY_AFTER.
    """
    now = now or datetime.now(timezone.utc)
    waiting = [batch_id for batch_id, retry_at in _retry_at.items() if now < retry_at]
    batch = session.scalars(
        select(ImportBatch)
        .where(ImportBatch.status.in_(UNDONE), ImportBatch.purged_at.is_(None),
               ImportBatch.id.not_in(waiting))
        .order_by(ImportBatch.created_at, ImportBatch.id)
        .limit(1)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)).first()
    if batch is None:
        session.commit()
        return None

    chunk = (select(ImportedLine.id)
             .where(ImportedLine.import_batch_id == batch.id,
                    ImportedLine.company_id == batch.company_id)
             .limit(chunk_rows))
    deleted = session.execute(
        delete(ImportedLine).where(ImportedLine.id.in_(chunk.scalar_subquery()))).rowcount
    batch_id, action = batch.id, ("revertida" if batch.status is BatchStatus.REVERTED
                                  else "descartada")
    finished = False
    if deleted < chunk_rows:
        # El archivo antes que la marca: marcada, nadie volvería a intentarlo. Si después
        # fallara el commit, la siguiente vuelta la termina: borrar dos veces no molesta.
        finished = remove_original(storage, batch, action)
        if finished:
            batch.purged_at = func.now()
            _retry_at.pop(batch_id, None)
        else:
            _retry_at[batch_id] = now + RETRY_AFTER
    session.commit()

    logger.info("Carga %s %s: %s líneas borradas%s", batch_id, action, deleted,
                ", terminada" if finished else "",
                extra={"batch_id": batch_id, "lines_deleted": deleted, "purged": finished})
    return batch_id


def purge_all(session: Session, *, storage: Storage | Path,
              chunk_rows: int = PURGE_CHUNK_ROWS, now: datetime | None = None) -> int:
    """Termina el borrado pendiente, salvo lo que espera para reintentarse. Para scripts
    y tests; devuelve los bloques hechos."""
    done = 0
    while purge_next(session, storage=storage, chunk_rows=chunk_rows, now=now) is not None:
        done += 1
    return done
