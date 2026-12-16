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

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.engine import get_engine
from app.services.imports.queue import claim_next_batch, process_batch

logger = logging.getLogger("insightflow.worker")


def work_once(session: Session, *, storage_dir: Path) -> uuid.UUID | None:
    """Procesa la siguiente carga de la cola. Devuelve su id, o None si no había ninguna."""
    claim = claim_next_batch(session)
    if claim is None:
        return None
    started = time.perf_counter()
    status = process_batch(session, claim, storage_dir=storage_dir)
    logger.info("Carga %s (intento %s): %s en %.1f s", claim.batch_id, claim.attempt,
                status.value if status else "retomada por otro trabajador",
                time.perf_counter() - started)
    return claim.batch_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Procesa las importaciones en cola.")
    parser.add_argument("--poll", type=float, default=2.0,
                        help="segundos de espera cuando la cola está vacía (por defecto, 2)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    storage_dir = get_settings().storage_dir
    logger.info("Trabajador en marcha. Archivos en %s. Ctrl+C para parar.", storage_dir)
    try:
        while True:
            with Session(get_engine()) as session:
                if work_once(session, storage_dir=storage_dir) is None:
                    time.sleep(args.poll)
    except KeyboardInterrupt:
        logger.info("Trabajador detenido.")


if __name__ == "__main__":
    main()
