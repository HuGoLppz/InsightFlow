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
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.engine import get_engine
from app.services import (activity, alert_mail, alerts, auth, benchmark, password_reset, report_mail,
                          scheduled_downloads, signup, two_factor)
from app.services.company_deletion import purge_next_company
from app.models import BatchStatus
from app.services.imports import auto_confirm
from app.services.imports.cleanup import purge_next
from app.services.shops import connections
from app.services.error_mail import reporter_from_settings
from app.services.mail import Mailer, mailer_from_settings
from app.services.storage import Storage, StorageUnavailable, storage_from_settings
from app.services.imports.queue import (DATABASE_DOWN, HEARTBEAT_EVERY, MAX_PROCESSING_PER_COMPANY,
                                        ClaimedBatch, Heartbeat, beat, claim_next_batch,
                                        process_batch)

logger = logging.getLogger("insightflow.worker")
MAX_OUTAGE_WAIT_S = 30       # Entre dos intentos sin PostgreSQL (T42) o sin el almacén (T50).
SESSION_SWEEP_EVERY = timedelta(hours=1)      # Limpieza de sesiones caducadas (entrada 49).
REPORTS_EVERY = timedelta(minutes=10)         # Informes por correo pendientes (D90).
ALERTS_EVERY = timedelta(seconds=15)          # Avisos tras una carga, y los del día (D111).
SHOPS_EVERY = timedelta(seconds=15)           # ¿Le toca a alguna tienda conectada? (D141).
BENCHMARK_EVERY = timedelta(hours=1)          # ¿Toca ya la comparación del mes? (D115).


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
    if status is BatchStatus.PENDING_REVIEW and auto_confirm.try_confirm(session, claim.batch_id):
        status = BatchStatus.CONFIRMED          # D138.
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
        two_factor.purge_expired(session, now=now)          # Y los logins a medias (D95).
        signup.purge_expired(session, now=now)              # Y las cuentas sin confirmar (D94).
        activity.purge_old(session, now=now)                # Y la actividad de más de 12 meses (D116).
        if purged:
            logger.info("Sesiones caducadas borradas: %s", purged, extra={"sessions_purged": purged})
        return purged


class AlertChecker:
    """Mira los avisos (D111) como mucho una vez cada `every` y solo cuando no hay
    importaciones: tras cambiar las cargas de una empresa y una vez al día."""

    def __init__(self, every: timedelta = ALERTS_EVERY) -> None:
        self.every = every
        self.last_run: datetime | None = None

    def run_if_due(self, session: Session, now: datetime | None = None) -> int | None:
        """Las empresas miradas, o None si aún no tocaba."""
        now = now or datetime.now(timezone.utc)
        if self.last_run is not None and now - self.last_run < self.every:
            return None
        self.last_run = now
        return alerts.run_due(session, now=now)


class BenchmarkRunner:
    """La comparación con otras tiendas (D115): mira como mucho una vez cada `every` si toca
    calcular el mes, y solo cuando no hay importaciones."""

    def __init__(self, every: timedelta = BENCHMARK_EVERY) -> None:
        self.every = every
        self.last_run: datetime | None = None

    def run_if_due(self, session: Session, now: datetime | None = None) -> int | None:
        """Los grupos guardados, o None si no tocaba."""
        now = now or datetime.now(timezone.utc)
        if self.last_run is not None and now - self.last_run < self.every:
            return None
        self.last_run = now
        return benchmark.run_due(session, now=now)


class ShopSyncer:
    """Trae los pedidos de las tiendas conectadas (D141), una por vuelta y solo cuando no hay
    importaciones. Con varios trabajadores, cada tienda la toma uno."""

    def __init__(self, storage: Storage | Path, cipher, every: timedelta = SHOPS_EVERY) -> None:
        self.storage, self.cipher, self.every = storage, cipher, every
        self.last_run: datetime | None = None

    def run_if_due(self, session: Session, now: datetime | None = None) -> uuid.UUID | None:
        """La conexión atendida, o None."""
        now = now or datetime.now(timezone.utc)
        if self.last_run is not None and now - self.last_run < self.every:
            return None
        self.last_run = now
        return connections.sync_next(session, storage=self.storage, cipher=self.cipher, now=now)


class ReportSender:
    """Envía los informes por correo que toquen (D90), como mucho una vez cada `every` y
    solo cuando no hay importaciones. Con varios trabajadores, cada periodo lo reserva uno."""

    def __init__(self, mailer: Mailer, settings: Settings,
                 every: timedelta = REPORTS_EVERY) -> None:
        self.mailer, self.settings, self.every = mailer, settings, every
        self.last_run: datetime | None = None

    def run_if_due(self, session: Session, now: datetime | None = None) -> int | None:
        """Los correos enviados, o None si aún no tocaba."""
        now = now or datetime.now(timezone.utc)
        if self.last_run is not None and now - self.last_run < self.every:
            return None
        self.last_run = now
        sent = (report_mail.send_due(session, mailer=self.mailer, settings=self.settings, now=now)
                + scheduled_downloads.send_due(session, mailer=self.mailer, settings=self.settings,
                                               now=now)
                + alert_mail.send_due(session, mailer=self.mailer, settings=self.settings, now=now))
        if sent:
            logger.info("Informes enviados por correo: %s", sent, extra={"reports_sent": sent})
        return sent


def run(engine: Engine, *, storage: Storage | Path, poll: float, max_processing: int,
        sleep: Callable[[float], None] = time.sleep, reports: ReportSender | None = None,
        shops: ShopSyncer | None = None) -> None:
    """Atiende la cola hasta que lo paren.

    Si PostgreSQL o el almacén de archivos dejan de responder, espera cada vez más, hasta
    MAX_OUTAGE_WAIT_S, y vuelve a probar: un reinicio de cualquiera de los dos no tiene que
    parar las importaciones. Cualquier otro error inesperado sí lo para.
    """
    sweeper = SessionSweeper()
    checker = AlertChecker()
    comparer = BenchmarkRunner()
    failures = 0
    while True:
        wait = 0.0
        try:
            with Session(engine) as session:
                if work_once(session, storage=storage, heartbeat_engine=engine,
                             max_processing=max_processing) is None:
                    sweeper.run_if_due(session)
                    checker.run_if_due(session)
                    comparer.run_if_due(session)
                    if shops:
                        shops.run_if_due(session)
                    if reports:
                        reports.run_if_due(session)
                    wait = poll
            if failures:
                logger.info("La base de datos y el almacén de archivos vuelven a responder")
                failures = 0
        except (*DATABASE_DOWN, StorageUnavailable) as exc:
            wait = min(poll * 2 ** min(failures, 10), MAX_OUTAGE_WAIT_S)
            failures += 1
            what = ("El almacén de archivos" if isinstance(exc, StorageUnavailable)
                    else "La base de datos")
            logger.warning("%s no responde; se reintenta en %s s: %s", what, wait,
                           str(exc.__cause__ or exc).splitlines()[0], extra={"failures": failures})
        if wait:
            sleep(wait)


def main() -> None:
    parser = argparse.ArgumentParser(description="Procesa las importaciones en cola.")
    parser.add_argument("--poll", type=float, default=2.0,
                        help="segundos de espera cuando la cola está vacía (por defecto, 2)")
    args = parser.parse_args()
    settings = get_settings()
    configure_logging(level=settings.log_level, fmt=settings.log_format)

    storage = storage_from_settings(settings)
    logger.info("Trabajador en marcha. Archivos en %s. Ctrl+C para parar.", storage.where(""))
    mailer = mailer_from_settings(settings)         # Sin correo no hay informes (D59).
    cipher = connections.cipher_from_settings(settings)
    try:
        run(get_engine(), storage=storage, poll=args.poll,
            reports=ReportSender(mailer, settings) if mailer else None,
            shops=ShopSyncer(storage, cipher) if cipher else None,
            max_processing=settings.import_max_processing_per_company)
    except KeyboardInterrupt:
        logger.info("Trabajador detenido.")
    except Exception as error:
        if reporter := reporter_from_settings(settings):        # D148.
            reporter.report(error, where="el trabajador", wait=True)
        raise


if __name__ == "__main__":
    main()
