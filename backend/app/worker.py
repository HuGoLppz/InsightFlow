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
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.engine import get_engine
from app.services import auth, password_reset
from app.services.company_deletion import purge_next_company
from app.services.imports.cleanup import purge_next
from app.services.storage import Storage, storage_from_settings
from app.services.imports.queue import (HEARTBEAT_EVERY, MAX_PROCESSING_PER_COMPANY,
                                        ClaimedBatch, Heartbeat, beat, claim_next_batch,
                                        process_batch)

logger = logging.getLogger("insightflow.worker")
SESSION_SWEEP_EVERY = timedelta(hours=1)      # Limpieza de sesiones caducadas (entrada 49).


def work_once(session: Session, *, storage: Storage | Path,
              heartbeat_engine: Engine | None = None,
              max_processing: int = MAX_PROCESSING_PER_COMPANY) -> uuid.UUID | None:
    """Procesa la siguiente carga de la cola o, si no hay, borra un bloque de una revertida
    o de una empresa cuyo margen para recuperarla ha pasado (D61).

    Las importaciones van primero: alguien espera su resultado. Devuelve el id de
    la carga o la empresa atendida, o None si no había nada que hacer. Con `heartbeat_engine`,
    mientras procesa renueva el latido de la carga desde otro hilo y con otra
    conexión (tarea E5).
    """
    claim = claim_next_batch(session, max_processing=max_processing)
    if claim is None:
        return (purge_next(session, storage=storage)
                or purge_next_company(session, storage=storage))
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


class SessionSweeper:
    """Limpia las sesiones caducadas como mucho una vez cada `every` (entrada 49).

    Va en el trabajador porque ya está siempre en marcha; solo cuando no hay
    importaciones, que tienen prioridad. Con varios trabajadores, cada uno lo hace
    por su cuenta: borrar dos veces lo mismo no hace daño.
    """

    def __init__(self, every: timedelta = SESSION_SWEEP_EVERY) -> None:
        self.every = every
        self.last_run: datetime | None = None

    def run_if_due(self, session: Session, now: datetime | None = None) -> int | None:
        """Las sesiones borradas, o None si aún no tocaba."""
        now = now or datetime.now(timezone.utc)
        if self.last_run is not None and now - self.last_run < self.every:
            return None
        self.last_run = now
        purged = auth.purge_expired_sessions(session, now=now)
        password_reset.purge_expired(session, now=now)      # Y los enlaces sin usar (D60).
        if purged:
            logger.info("Sesiones caducadas borradas: %s", purged, extra={"sessions_purged": purged})
        return purged


def main() -> None:
    parser = argparse.ArgumentParser(description="Procesa las importaciones en cola.")
    parser.add_argument("--poll", type=float, default=2.0,
                        help="segundos de espera cuando la cola está vacía (por defecto, 2)")
    args = parser.parse_args()
    settings = get_settings()
    configure_logging(level=settings.log_level, fmt=settings.log_format)

    storage = storage_from_settings(settings)
    sweeper = SessionSweeper()
    logger.info("Trabajador en marcha. Archivos en %s. Ctrl+C para parar.", storage.where(""))
    try:
        while True:
            with Session(get_engine()) as session:
                if work_once(session, storage=storage, heartbeat_engine=get_engine(),
                             max_processing=settings.import_max_processing_per_company) is None:
                    sweeper.run_if_due(session)
                    time.sleep(args.poll)
    except KeyboardInterrupt:
        logger.info("Trabajador detenido.")


if __name__ == "__main__":
    main()
