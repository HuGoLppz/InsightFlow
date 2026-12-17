"""Trabajador de importaciones (T9).

Toma las cargas en cola, las importa y las deja pendientes de revisar. Se pueden
arrancar varios a la vez: nunca toman la misma carga.

Desde backend/, con el entorno activado y la base de datos levantada:

    python -m app.worker

Ctrl+C lo detiene. Si se corta a mitad de una carga, otro trabajador (o este, al
volver a arrancar) la retoma pasados unos minutos (regla 4 de la tarea 3.4).
"""

from __future__ import annotations

import argparse
import logging
import time
import uuid
from pathlib import Path

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.engine import get_engine
from app.services.imports.cleanup import purge_next
from app.services.storage import Storage, storage_from_settings
from app.services.imports.queue import (HEARTBEAT_EVERY, MAX_PROCESSING_PER_COMPANY,
                                        ClaimedBatch, Heartbeat, beat, claim_next_batch,
                                        process_batch)

logger = logging.getLogger("insightflow.worker")


def work_once(session: Session, *, storage: Storage | Path,
              heartbeat_engine: Engine | None = None,
              max_processing: int = MAX_PROCESSING_PER_COMPANY) -> uuid.UUID | None:
    """Procesa la siguiente carga de la cola o, si no hay, borra un bloque de una revertida.

    Las importaciones van primero: alguien espera su resultado. Devuelve el id de
    la carga atendida, o None si no había nada que hacer. Con `heartbeat_engine`,
    mientras procesa renueva el latido de la carga desde otro hilo y con otra
    conexión (tarea E5).
    """
    claim = claim_next_batch(session, max_processing=max_processing)
    if claim is None:
        return purge_next(session, storage=storage)
    started = time.perf_counter()
    if heartbeat_engine is None:
        status = process_batch(session, claim, storage=storage)
    else:
        with Heartbeat(_beater(heartbeat_engine, claim), every=HEARTBEAT_EVERY.total_seconds()):
            status = process_batch(session, claim, storage=storage)
    outcome = status.value if status else "taken_over"
    duration_s = round(time.perf_counter() - started, 1)
    logger.info("Carga %s (intento %s): %s en %s s", claim.batch_id, claim.attempt, outcome,
                duration_s, extra={"batch_id": claim.batch_id, "attempt": claim.attempt,
                                   "outcome": outcome, "duration_s": duration_s})
    return claim.batch_id


def _beater(engine: Engine, claim: ClaimedBatch):
    def beat_once() -> bool:
        with Session(engine) as session:
            return beat(session, claim)
    return beat_once


def main() -> None:
    parser = argparse.ArgumentParser(description="Procesa las importaciones en cola.")
    parser.add_argument("--poll", type=float, default=2.0,
                        help="segundos de espera cuando la cola está vacía (por defecto, 2)")
    args = parser.parse_args()
    settings = get_settings()
    configure_logging(level=settings.log_level, fmt=settings.log_format)

    storage = storage_from_settings(settings)
    logger.info("Trabajador en marcha. Archivos en %s. Ctrl+C para parar.", storage.where(""))
    try:
        while True:
            with Session(get_engine()) as session:
                if work_once(session, storage=storage, heartbeat_engine=get_engine(),
                             max_processing=settings.import_max_processing_per_company) is None:
                    time.sleep(args.poll)
    except KeyboardInterrupt:
        logger.info("Trabajador detenido.")


if __name__ == "__main__":
    main()
