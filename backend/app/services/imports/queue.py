"""Cola de importaciones y revisión antes de confirmar (T9, D20).

    enqueue_import      la API guarda el archivo y deja la carga en cola
    claim_next_batch    un trabajador toma la carga más antigua (SKIP LOCKED)
    process_batch       el trabajador la importa: queda pendiente de revisar, o fallida
    confirm_batch       el usuario la confirma: desde ese momento cuenta en los análisis
    discard_batch       o la descarta: el trabajador borra después sus líneas y su archivo

Reglas de la tarea 3.4, aprobadas por el usuario:
1. Solo las cargas confirmadas cuentan en los análisis (sales.counted_sales_lines).
2. Descartar borra las líneas y el archivo, y conserva la carga como historial.
3. El aviso de archivo repetido cuenta las cargas en cola, en proceso y pendientes.
4. Si el procesamiento se interrumpe, se reintenta una vez; a la segunda, fallida.
5. Las cargas pendientes de revisar no caducan.

Por bloques (etapa E, tarea E3): el trabajador lee el archivo por bloques y
escribe cada bloque de líneas e incidencias en su propia transacción, corta.
Mientras tanto la carga está «procesando» y sus líneas no cuentan (regla 1), así
que el resultado sigue siendo todo o nada: si algo falla, se borra lo escrito y
la carga queda fallida; si el trabajador se cae, el reintento empieza borrando
lo que dejó. Antes de cada bloque se comprueba, con la carga bloqueada, que
ningún otro trabajador la ha retomado.
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
from pydantic import ValidationError
from sqlalchemy import Text, cast, func, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.orm import Session

from app import i18n
from app.i18n import msg
from app.models import BatchStatus, ImportBatch, ImportedLine
from app.services import activity
from app.services.activity import Action
from app.services import saved_results
from app.services.access import CompanyAccess, Permission
from app.services.imports import overlaps
from app.services.imports.persistence import (
    MAX_FILE_BYTES, MAX_ROWS, STATUS_LABELS, BatchNotReady, batch_prefix, check_file_size, check_not_imported,
    delete_issues, delete_lines, discard_stored, insert_issues, insert_lines, locked_batch,
    new_batch, open_original, refresh_statistics, rewrite_lines, store_original, summary_of_lines,
    write_summary)
from app.services.storage import Storage, StorageUnavailable, as_storage
from app.services.imports.canonical import CanonicalLine
from app.services.imports.issues import Issue
from app.services.imports.pipeline import (CHUNK_ROWS, SourceFormatError, TooManyRows,
                                           file_sha256, stream_import)
from app.services.imports.profile import ImportProfile

# Regla 4: una carga interrumpida se reintenta una vez.
MAX_ATTEMPTS = 2
# Latido (tarea E5): mientras procesa, el trabajador actualiza heartbeat_at cada
# HEARTBEAT_EVERY. Una carga sin latido durante STALE_AFTER (cuatro latidos
# perdidos) es de un trabajador que se cayó, tarde lo que tarde el archivo.
HEARTBEAT_EVERY = timedelta(seconds=30)
STALE_AFTER = timedelta(minutes=2)

# Cuotas por empresa (D25, tarea E6): que una empresa con muchos archivos no
# acapare a los trabajadores ni llene la cola. Son los valores por defecto; la API
# y el trabajador pasan los de la configuración (IMPORT_MAX_… en .env).
MAX_PROCESSING_PER_COMPANY = 2
MAX_UNFINISHED_PER_COMPANY = 10      # En cola o procesándose.
_CANDIDATE_COMPANIES = 20
# Espacios de nombres de los bloqueos consultivos por empresa (pg_advisory_xact_lock).
_ENQUEUE_LOCK = 1
_CLAIM_LOCK = 2
_CONFIRM_LOCK = 3


# PostgreSQL no responde o ha cortado la conexión. Las de psycopg, sin envolver, salen de COPY.
DATABASE_DOWN = (OperationalError, InterfaceError, psycopg.OperationalError, psycopg.InterfaceError)


class TooManyImports(Exception):
    """La empresa ya tiene el máximo de importaciones sin terminar de procesar (D25)."""

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ClaimedBatch:
    """Una carga tomada por un trabajador, en su intento número `attempt`."""
    batch_id: uuid.UUID
    attempt: int


def enqueue_import(
    session: Session,
    *,
    access: CompanyAccess,
    path: Path | str,
    profile: ImportProfile,
    storage: Storage | Path,
    profile_id: uuid.UUID | None = None,
    original_filename: str | None = None,
    max_bytes: int = MAX_FILE_BYTES,
    allow_duplicate_file: bool = False,
    max_unfinished: int = MAX_UNFINISHED_PER_COMPANY,
    api_key_name: str | None = None,
    connection_id: uuid.UUID | None = None,
    start: bool = False,
) -> ImportBatch:
    """Guarda el archivo y deja la carga en cola. No lee el contenido: es inmediato.

    Requiere el permiso de importar. Lanza ImportRejected si el archivo supera el
    tamaño máximo, FileAlreadyImported si la empresa ya lo tiene en una carga
    activa, salvo que `allow_duplicate_file` lo confirme (D4), y TooManyImports si
    ya tiene `max_unfinished` cargas sin terminar de procesar (D25). Hace commit.

    El archivo se guarda fuera de toda transacción (T45): subirlo a S3 puede tardar, y
    mientras tanto ocuparía una conexión y bloquearía las demás subidas de la empresa.
    Por eso se comprueba dos veces: antes, para no subirlo en balde, y al guardar la carga.

    Con `start`, la carga nace «procesando», en su primer intento, para quien la va a procesar.
    """
    access.require(Permission.IMPORT)
    path = Path(path)
    size = check_file_size(path, max_bytes)

    storage = as_storage(storage)
    sha256 = file_sha256(path)

    def check() -> None:
        _check_quota(session, access.company_id, max_unfinished)
        check_not_imported(session, access.company_id, sha256, allow_duplicate_file)

    try:
        check()
        session.commit()        # Suelta la conexión y los bloqueos antes de subirlo.
    except BaseException:
        session.rollback()
        raise

    batch = new_batch(access, profile=profile, profile_id=profile_id, path=path,
                      original_filename=original_filename, sha256=sha256, size=size)
    batch.uploaded_with_key = api_key_name
    batch.connection_id = connection_id          # D141.
    if start:       # La procesa quien la sube (D92): ningún trabajador la toma entretanto.
        batch.status, batch.attempts = BatchStatus.PROCESSING, 1
        batch.processing_started_at = batch.heartbeat_at = func.now()
    batch.id = uuid.uuid7()     # El archivo se guarda antes que la fila: hace falta ya.
    try:
        store_original(storage, batch, path)
        check()
        session.add(batch)
        _record(session, access, Action.IMPORT_UPLOADED, batch,
                detail=api_key_name or "")
        session.commit()
    except BaseException:
        session.rollback()
        discard_stored(storage, batch_prefix(batch))
        raise
    return batch


@dataclass(frozen=True, slots=True)
class QueueStats:
    """Estado de la cola, para /health y para vigilarla (tarea E1)."""
    queued: int
    processing: int
    # Procesándose desde hace más del plazo: su trabajador probablemente se cayó.
    stalled: int
    oldest_queued_seconds: float | None
    # Revertidas o descartadas cuyo borrado aún no ha terminado (tarea E4).
    pending_purge: int = 0


def queue_stats(session: Session, *, stale_after: timedelta = STALE_AFTER) -> QueueStats:
    """Cuántas cargas esperan o se procesan, de todas las empresas. Solo recuentos."""
    queued = ImportBatch.status == BatchStatus.QUEUED
    processing = ImportBatch.status == BatchStatus.PROCESSING
    row = session.execute(
        select(func.count().filter(queued),
               func.count().filter(processing),
               func.count().filter(processing,
                                   ImportBatch.heartbeat_at < func.now() - stale_after),
               func.extract("epoch", func.now() - func.min(ImportBatch.created_at).filter(queued)))
        .where(ImportBatch.status.in_([BatchStatus.QUEUED, BatchStatus.PROCESSING]))).one()
    oldest = None if row[3] is None else max(float(row[3]), 0.0)
    pending_purge = session.scalar(
        select(func.count())
        .where(ImportBatch.status.in_([BatchStatus.REVERTED, BatchStatus.DISCARDED]),
               ImportBatch.purged_at.is_(None)))
    return QueueStats(queued=row[0], processing=row[1], stalled=row[2],
                      oldest_queued_seconds=oldest, pending_purge=pending_purge)


def claim_next_batch(session: Session, *,
                     stale_after: timedelta = STALE_AFTER,
                     max_processing: int = MAX_PROCESSING_PER_COMPANY) -> ClaimedBatch | None:
    """Toma la siguiente carga que espera trabajo, o None si no hay ninguna.

    Primero retoma las que llevan más de `stale_after` sin latido: su trabajador
    se cayó (regla 4, tarea E5). Si ya se intentaron MAX_ATTEMPTS veces, quedan
    fallidas. Después, una en cola, por turnos entre empresas (D25, tarea E6).

    FOR UPDATE SKIP LOCKED: varios trabajadores a la vez nunca toman la misma carga.
    Hace commit.
    """
    while True:
        batch = session.scalars(
            select(ImportBatch)
            .where(ImportBatch.status == BatchStatus.PROCESSING,
                   ImportBatch.heartbeat_at < func.now() - stale_after)
            .order_by(ImportBatch.created_at, ImportBatch.id)
            .limit(1)
            .with_for_update(skip_locked=True)
            # Lo que dice la base de datos ahora, no lo que la sesión recuerda de antes.
            .execution_options(populate_existing=True)).first()
        if batch is None:
            break
        if batch.attempts < MAX_ATTEMPTS:
            return _start(session, batch)
        logger.warning("Carga %s interrumpida %s veces: queda fallida", batch.id, batch.attempts)
        _fail(batch, msg("el procesamiento se interrumpió {attempts} veces. Vuelve a importar el "
                         "archivo; si se repite, revisa su tamaño", attempts=batch.attempts))
        session.commit()

    batch = _next_in_turn(session, max_processing)
    if batch is None:
        session.commit()
        return None
    return _start(session, batch)


def _next_in_turn(session: Session, max_processing: int) -> ImportBatch | None:
    """Bloquea la siguiente carga en cola según los turnos entre empresas (D25).

    Le toca a la empresa con menos cargas procesándose y, a igualdad, a la que
    tiene la carga en cola más antigua. Una empresa con `max_processing` cargas
    en marcha espera. Un bloqueo consultivo por empresa evita que dos trabajadores
    la superen a la vez: si otro está tomando una carga de esa empresa, se pasa a
    la siguiente, sin esperar.
    """
    first_queued = (
        select(ImportBatch.id, ImportBatch.company_id, ImportBatch.created_at)
        .where(ImportBatch.status == BatchStatus.QUEUED)
        .ext(distinct_on(ImportBatch.company_id))
        .order_by(ImportBatch.company_id, ImportBatch.created_at, ImportBatch.id)).subquery()
    active = (
        select(ImportBatch.company_id, func.count().label("n"))
        .where(ImportBatch.status == BatchStatus.PROCESSING)
        .group_by(ImportBatch.company_id)).subquery()
    in_progress = func.coalesce(active.c.n, 0)
    candidates = session.execute(
        select(first_queued.c.company_id)
        .outerjoin(active, active.c.company_id == first_queued.c.company_id)
        .where(in_progress < max_processing)
        .order_by(in_progress, first_queued.c.created_at, first_queued.c.id)
        .limit(_CANDIDATE_COMPANIES)).scalars().all()

    for company_id in candidates:
        if not session.scalar(select(func.pg_try_advisory_xact_lock(
                _CLAIM_LOCK, func.hashtext(cast(company_id, Text))))):
            continue
        # Con el bloqueo de la empresa, el recuento ya no puede cambiar por debajo.
        if _count(session, company_id, BatchStatus.PROCESSING) >= max_processing:
            continue
        batch = session.scalars(
            select(ImportBatch)
            .where(ImportBatch.company_id == company_id, ImportBatch.status == BatchStatus.QUEUED)
            .order_by(ImportBatch.created_at, ImportBatch.id)
            .limit(1)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)).first()
        if batch is not None:
            return batch
    return None


def _start(session: Session, batch: ImportBatch) -> ClaimedBatch:
    batch.status = BatchStatus.PROCESSING
    batch.attempts += 1
    batch.processing_started_at = func.now()
    batch.heartbeat_at = func.now()
    session.commit()
    return ClaimedBatch(batch_id=batch.id, attempt=batch.attempts)


def process_batch(session: Session, claim: ClaimedBatch, *, storage: Storage | Path,
                  max_rows: int = MAX_ROWS, chunk_rows: int = CHUNK_ROWS) -> BatchStatus | None:
    """Importa una carga tomada de la cola, por bloques. Hace commit.

    Termina pendiente de revisar o fallida, con el motivo. Si mientras tanto otro
    trabajador retomó la carga (este se dio por caído), deja de escribir y devuelve
    None: lo que haya escrito lo borra el otro al empezar.

    Si es la base de datos la que falla (DATABASE_DOWN), lanza el error y la carga se queda
    «procesando»: no es culpa del archivo, y sin latido se retoma sola (regla 4, T42). Si es el
    almacén de archivos (StorageUnavailable), también lo lanza, y la carga vuelve a la cola sin
    gastar el intento (T50).
    """
    batch = session.get(ImportBatch, claim.batch_id)
    company_id = batch.company_id
    try:
        _clear(session, claim)                      # Lo que dejó un intento anterior.
        profile = ImportProfile.model_validate(batch.profile_snapshot)
        with open_original(as_storage(storage), batch) as original:
            summary = stream_import(original, profile, _BatchWriter(session, claim, company_id),
                                    chunk_rows=chunk_rows, max_rows=max_rows)
    except _LostClaim:
        session.rollback()
        logger.warning("La carga %s ya no es de este trabajador (intento %s): deja de escribir",
                       claim.batch_id, claim.attempt)
        return None
    except (SourceFormatError, ValidationError, TooManyRows) as exc:
        return _finish_failed(session, claim, str(exc))
    except FileNotFoundError:
        session.rollback()
        logger.error("No está el archivo original de la carga %s", claim.batch_id)
        return _finish_failed(session, claim, msg("no se encuentra el archivo original de la carga: "
                                                  "vuelve a importarlo"))
    except StorageUnavailable:
        _requeue(session, claim)
        raise
    except DATABASE_DOWN:
        raise
    except Exception:
        session.rollback()
        logger.exception("Error inesperado al procesar la carga %s", claim.batch_id)
        return _finish_failed(session, claim, msg("error inesperado al procesar el archivo"))

    try:
        if not _still_ours(session, claim):
            return None
        batch = session.get(ImportBatch, claim.batch_id)
        write_summary(batch, summary)
        if summary.rows_imported == 0:
            # D17: sin filas válidas no se guarda ninguna línea; las incidencias
            # que ya están guardadas explican por qué.
            _fail(batch, msg("el archivo no tiene ninguna fila válida: no se ha guardado nada. "
                             "Revisa los errores del informe"))
            session.commit()
            return BatchStatus.FAILED
        refresh_statistics(session)     # Antes de que alguien pueda confirmarla.
        batch.status = BatchStatus.PENDING_REVIEW
        session.commit()
        return BatchStatus.PENDING_REVIEW
    except DATABASE_DOWN:
        raise
    except Exception:
        session.rollback()
        logger.exception("Error inesperado al guardar la carga %s", claim.batch_id)
        return _finish_failed(session, claim, msg("error inesperado al guardar la carga"))


def _requeue(session: Session, claim: ClaimedBatch) -> None:
    """Devuelve la carga a la cola como estaba: su archivo ni se ha leído. Hace commit."""
    session.rollback()
    session.execute(
        update(ImportBatch)
        .where(ImportBatch.id == claim.batch_id, ImportBatch.status == BatchStatus.PROCESSING,
               ImportBatch.attempts == claim.attempt)
        .values(status=BatchStatus.QUEUED, attempts=ImportBatch.attempts - 1,
                processing_started_at=None, heartbeat_at=None)
        .execution_options(synchronize_session=False))
    session.commit()


def confirm_batch(session: Session, *, access: CompanyAccess, batch_id: uuid.UUID,
                  only_new: bool = False, automatic: bool = False) -> ImportBatch:
    """El usuario da por buena la carga: desde ahora cuenta en los análisis (D20).

    Con `only_new`, antes quita las líneas que ya están en otra carga confirmada (D137); si no
    queda ninguna, falla. Con `automatic`, la confirma el trabajador (D138). Confirmar una
    carga ya confirmada no hace nada. Requiere el permiso de importar. Hace commit.
    """
    access.require(Permission.IMPORT)
    try:
        # De una en una por empresa: dos cargas con las mismas ventas, confirmadas a la vez,
        # no se verían la una a la otra.
        session.execute(select(func.pg_advisory_xact_lock(
            _CONFIRM_LOCK, func.hashtext(cast(access.company_id, Text)))))
        batch = locked_batch(session, access, batch_id)
        if batch.status is BatchStatus.PENDING_REVIEW:
            if only_new:
                _keep_only_new(session, access, batch)
            if batch.connection_id is not None:
                _replace_earlier_versions(session, batch)
            batch.status = BatchStatus.CONFIRMED
            batch.confirmed_at = datetime.now(timezone.utc)
            batch.auto_confirmed = automatic
            batch.review_reason = None
            _record(session, access, Action.IMPORT_AUTO_CONFIRMED if automatic
                    else Action.IMPORT_CONFIRMED, batch)
            saved_results.forget(session, access.company_id)
        elif batch.status is not BatchStatus.CONFIRMED:
            raise BatchNotReady(msg("la carga está {status}: solo se puede confirmar una carga "
                                    "pendiente de revisar", status=msg(STATUS_LABELS[batch.status])))
        session.commit()
    except BaseException:
        session.rollback()
        raise
    return batch


def _keep_only_new(session: Session, access: CompanyAccess, batch: ImportBatch) -> None:
    repeated = overlaps.repeated_line_ids(session, access=access, batch_id=batch.id)
    if not repeated:
        return
    if len(repeated) >= batch.summary["rows_imported"]:
        raise BatchNotReady(msg("todas las líneas de esta carga ya están en otra: no hay nada "
                                "nuevo que confirmar. Descártala"))
    rewrite_lines(session, batch, without=repeated)
    batch.summary = summary_of_lines(session, batch) | {"lines_already_imported": len(repeated)}


def _replace_earlier_versions(session: Session, batch: ImportBatch) -> None:
    """Los pedidos de esta carga que ya trajo otra de la misma tienda: vale lo de ahora (D141)."""
    orders = select(ImportedLine.document_id).where(ImportedLine.company_id == batch.company_id,
                                                    ImportedLine.import_batch_id == batch.id)
    old: dict[uuid.UUID, list[int]] = {}
    for batch_id, line_id in session.execute(
            select(ImportedLine.import_batch_id, ImportedLine.id)
            .join(ImportBatch, ImportBatch.id == ImportedLine.import_batch_id)
            .where(ImportedLine.company_id == batch.company_id, ImportBatch.company_id == batch.company_id,
                   ImportBatch.connection_id == batch.connection_id, ImportBatch.id != batch.id,
                   ImportBatch.status == BatchStatus.CONFIRMED, ImportedLine.document_id.in_(orders))):
        old.setdefault(batch_id, []).append(line_id)
    for batch_id, lines in sorted(old.items()):
        earlier = session.get(ImportBatch, batch_id, with_for_update=True)
        rewrite_lines(session, earlier, without=lines)
        earlier.summary = summary_of_lines(session, earlier)


def _record(session: Session, access: CompanyAccess, action: Action, batch: ImportBatch,
            detail: str = "") -> None:
    activity.record(session, company_id=access.company_id, user_id=access.user_id, action=action,
                    target=batch.source_filename, detail=detail)


_DISCARDABLE = (BatchStatus.QUEUED, BatchStatus.PENDING_REVIEW, BatchStatus.FAILED)


def discard_batch(session: Session, *, access: CompanyAccess, batch_id: uuid.UUID) -> ImportBatch:
    """El usuario no quiere la carga: sus líneas y su archivo se borran (regla 2).

    Solo cambia el estado; el borrado lo hace después el trabajador (cleanup.py,
    tarea E4). La carga se conserva como historial, con su resumen y sus incidencias. Se puede
    descartar una carga en cola, pendiente de revisar o fallida; una confirmada se
    revierte. Descartar dos veces no hace nada. Requiere el permiso de importar.
    Hace commit.
    """
    access.require(Permission.IMPORT)
    try:
        batch = locked_batch(session, access, batch_id)
        if batch.status is BatchStatus.DISCARDED:
            session.commit()
            return batch
        if batch.status not in _DISCARDABLE:
            raise BatchNotReady(msg(
                "la carga está {status}: no se puede descartar. Para deshacerla, reviértela"
                if batch.status is BatchStatus.CONFIRMED else
                "la carga está {status}: no se puede descartar.",
                status=msg(STATUS_LABELS[batch.status])))
        batch.status = BatchStatus.DISCARDED
        # Si había fallado, conserva el motivo: es parte del historial.
        batch.discarded_at = datetime.now(timezone.utc)
        _record(session, access, Action.IMPORT_DISCARDED, batch)
        session.commit()
    except BaseException:
        session.rollback()
        raise
    return batch


# --- Cuotas por empresa (tarea E6) -----------------------------------------------

def _count(session: Session, company_id: uuid.UUID, *statuses: BatchStatus) -> int:
    return session.scalar(select(func.count()).where(ImportBatch.company_id == company_id,
                                                     ImportBatch.status.in_(statuses)))


def _check_quota(session: Session, company_id: uuid.UUID, max_unfinished: int) -> None:
    """Rechaza la subida si la empresa ya tiene `max_unfinished` cargas sin procesar.

    El bloqueo consultivo de la empresa dura hasta el commit de la subida: dos
    subidas a la vez no pueden pasar las dos con la última plaza.
    """
    session.execute(select(func.pg_advisory_xact_lock(
        _ENQUEUE_LOCK, func.hashtext(cast(company_id, Text)))))
    unfinished = _count(session, company_id, BatchStatus.QUEUED, BatchStatus.PROCESSING)
    if unfinished >= max_unfinished:
        raise TooManyImports(msg(
            "la empresa ya tiene {unfinished} importaciones sin terminar de procesar, el máximo es "
            "{max}: espera a que termine alguna antes de subir otra",
            unfinished=unfinished, max=max_unfinished))


# --- Latido (tarea E5) -----------------------------------------------------------

def beat(session: Session, claim: ClaimedBatch) -> bool:
    """Renueva el latido de la carga si sigue siendo de este trabajador. Hace commit."""
    renewed = session.execute(
        update(ImportBatch)
        .where(ImportBatch.id == claim.batch_id, ImportBatch.status == BatchStatus.PROCESSING,
               ImportBatch.attempts == claim.attempt)
        .values(heartbeat_at=func.now())).rowcount
    session.commit()
    return renewed == 1


class Heartbeat:
    """Llama a `beat` cada `every` segundos en un hilo aparte mientras dura el bloque `with`.

    En un hilo, y no entre bloque y bloque de la importación, para que el latido no
    dependa de cuánto tarde cada parte: abrir un Excel grande o recorrer filas
    que no producen líneas también lleva tiempo. Si un latido falla, se registra
    y se sigue intentando.
    """

    def __init__(self, beat: Callable[[], bool], every: float) -> None:
        self._beat = beat
        self._every = every
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="heartbeat", daemon=True)

    def __enter__(self) -> Heartbeat:
        self._thread.start()
        return self

    def __exit__(self, *exc_info) -> None:
        self._stop.set()
        self._thread.join()

    def _run(self) -> None:
        while not self._stop.wait(self._every):
            try:
                self._beat()
            except Exception as exc:
                logger.warning("No se pudo renovar el latido: %s", exc)


# --- Detalles -------------------------------------------------------------------

class _LostClaim(Exception):
    """Otro trabajador retomó la carga mientras este la procesaba."""


class _BatchWriter:
    """Escribe cada bloque de la importación en su propia transacción (tarea E3)."""

    def __init__(self, session: Session, claim: ClaimedBatch, company_id: uuid.UUID) -> None:
        self.session = session
        self.claim = claim
        self.company_id = company_id

    def lines(self, lines: list[CanonicalLine]) -> None:
        self._write(insert_lines, lines)

    def issues(self, issues: list[Issue]) -> None:
        self._write(insert_issues, issues)

    def _write(self, insert, rows) -> None:
        if not _still_ours(self.session, self.claim):
            raise _LostClaim()
        insert(self.session, self.company_id, self.claim.batch_id, rows)
        self.session.commit()


def _clear(session: Session, claim: ClaimedBatch) -> None:
    """Borra las líneas y las incidencias de la carga, si sigue siendo de este trabajador."""
    if not _still_ours(session, claim):
        raise _LostClaim()
    batch = session.get(ImportBatch, claim.batch_id)
    delete_lines(session, batch)
    delete_issues(session, batch)
    session.commit()

def _still_ours(session: Session, claim: ClaimedBatch) -> bool:
    """Bloquea la carga y comprueba que nadie la ha retomado desde que se tomó."""
    status, attempts = session.execute(
        select(ImportBatch.status, ImportBatch.attempts)
        .where(ImportBatch.id == claim.batch_id)
        .with_for_update()).one()
    if status is BatchStatus.PROCESSING and attempts == claim.attempt:
        return True
    logger.warning("La carga %s ya no es de este trabajador (intento %s): no se guarda nada",
                   claim.batch_id, claim.attempt)
    session.rollback()
    return False


def _finish_failed(session: Session, claim: ClaimedBatch, reason: str) -> BatchStatus | None:
    """Deja la carga fallida, sin nada de lo que se llegó a escribir."""
    if not _still_ours(session, claim):
        return None
    batch = session.get(ImportBatch, claim.batch_id)
    delete_lines(session, batch)
    delete_issues(session, batch)
    _fail(batch, reason)
    session.commit()
    return BatchStatus.FAILED


def _fail(batch: ImportBatch, reason: str) -> None:
    batch.status = BatchStatus.FAILED
    batch.failure_reason, batch.failure_i18n = reason, i18n.dump(reason)
