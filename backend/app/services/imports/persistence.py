"""Guardar, consultar y revertir cargas (tareas 2.3 a 2.6), y los pasos que comparte la cola.

Hay dos formas de importar, con los mismos pasos:

- save_import: importación directa, de una vez y ya confirmada. Es para scripts y
  tests; no pasa por la revisión. Todo o nada: si algo falla, no queda ni la carga,
  ni sus líneas, ni sus incidencias, ni la copia del archivo.
- La cola (queue.py), que es la que usa la API: el archivo se guarda en cola, un
  trabajador lo procesa y el usuario revisa la carga antes de confirmarla (T9, D20).

Decisiones D4 (archivo repetido), D15 (archivo original), D16 (límites) y D17 (filas válidas).

Revertir una carga borra sus líneas y su archivo original, y la conserva como
historial con su resumen y sus incidencias (InsightFlow.md §6.7).

Las operaciones públicas reciben un CompanyAccess (app.services.access), que
prueba que el usuario es miembro de la empresa, y comprueban que su rol lo permite
(D14, D19). Todas filtran por la empresa de ese acceso.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select, text, tuple_
from sqlalchemy.orm import Session

from app import i18n
from app.i18n import N_, msg
from app.models import (ACTIVE_BATCH_STATUSES, BatchStatus, Company, ImportBatch, ImportIssue,
                        ImportedLine)
from app.services import activity
from app.services.activity import Action
from app.services import saved_results
from app.services.access import CompanyAccess, Permission
from app.services.errors import Conflict, NotFound
from app.services.imports.canonical import CanonicalLine
from app.services.imports.issues import Issue, Level
from app.services.imports.parsing import thousands
from app.services.imports.pipeline import TYPES_WITH_COST, ImportResult, ImportSummary, file_sha256, run_import
from app.services.imports.profile import ImportProfile
from app.services.pagination import InvalidCursor, Page, decode_cursor, encode_cursor
from app.services.storage import Storage, as_storage

# D16
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_ROWS = 1_000_000

_CANONICAL_FIELDS = [f.name for f in dataclasses.fields(CanonicalLine)]

logger = logging.getLogger(__name__)


class ImportRejected(Exception):
    """La importación no se guarda: supera un límite o no tiene ninguna fila válida."""


class FileAlreadyImported(ImportRejected):
    """La empresa ya tiene una carga activa con este mismo archivo (D4).

    No es un error del archivo: se puede importar de nuevo confirmándolo con
    `allow_duplicate_file=True`.
    """

    def __init__(self, previous: ImportBatch, timezone_name: str) -> None:
        self.previous_batch_id = previous.id
        # En la hora de la empresa, como el resto de la aplicación. El identificador de
        # la carga va aparte (previous_batch_id): el frontend la enlaza (entrada 47).
        when = previous.created_at.astimezone(ZoneInfo(timezone_name))
        super().__init__(msg(
            "Este archivo ya se importó el {day} a las {time} como «{file}». Si quieres importarlo "
            "otra vez, confírmalo.", day=f"{when:%d/%m/%Y}", time=f"{when:%H:%M}",
            file=previous.source_filename))


class BatchNotFound(NotFound):
    """La carga no existe en esta empresa.

    Es el mismo error si existe en otra empresa: no se revela su existencia.
    """


class BatchNotReady(Conflict):
    """La carga no está en el estado que permite esta operación."""


STATUS_LABELS = {
    BatchStatus.QUEUED: N_("en cola"),
    BatchStatus.PROCESSING: N_("procesándose"),
    BatchStatus.PENDING_REVIEW: N_("pendiente de revisar"),
    BatchStatus.CONFIRMED: N_("confirmada"),
    BatchStatus.DISCARDED: N_("descartada"),
    BatchStatus.FAILED: N_("fallida"),
    BatchStatus.REVERTED: N_("revertida"),
}


@dataclass(frozen=True)
class SavedImport:
    batch: ImportBatch
    result: ImportResult


def save_import(
    session: Session,
    *,
    access: CompanyAccess,
    path: Path | str,
    profile: ImportProfile,
    storage: Storage | Path,
    profile_id: uuid.UUID | None = None,
    original_filename: str | None = None,
    max_bytes: int = MAX_FILE_BYTES,
    max_rows: int = MAX_ROWS,
    allow_duplicate_file: bool = False,
) -> SavedImport:
    """Importa `path` con `profile` y lo guarda como una carga ya confirmada.

    Importación directa, sin cola ni revisión: para scripts y tests. La API usa
    la cola (queue.py), que deja revisar la carga antes de confirmarla (D20).

    Requiere el permiso de importar. La carga registra qué usuario la hizo.

    `profile_id` es el perfil guardado en import_profiles, si el perfil viene de
    ahí; los perfiles incluidos en el código no tienen fila.

    Si la empresa ya tiene una carga activa con el mismo archivo, lanza
    FileAlreadyImported, salvo que `allow_duplicate_file` lo confirme (D4).
    Hace commit.
    """
    access.require(Permission.IMPORT)
    path = Path(path)
    size = check_file_size(path, max_bytes)

    storage = as_storage(storage)
    stored: str | None = None
    try:
        # Antes de leer el archivo: si ya está importado, el aviso es inmediato.
        sha256 = file_sha256(path)
        check_not_imported(session, access.company_id, sha256, allow_duplicate_file)

        result = run_import(path, profile)
        check_result(result, max_rows)

        batch = new_batch(access, profile=profile, profile_id=profile_id, path=path,
                          original_filename=original_filename, sha256=sha256, size=size)
        batch.summary = summary_to_json(result.summary)
        batch.status = BatchStatus.CONFIRMED
        batch.confirmed_at = datetime.now(timezone.utc)
        session.add(batch)
        session.flush()     # Asigna batch.id, que hace falta para la carpeta y las líneas.

        stored = store_original(storage, batch, path)
        write_result(session, batch, result)
        refresh_statistics(session)
        session.commit()
    except BaseException:
        session.rollback()
        if stored is not None:
            discard_stored(storage, stored)
        raise

    return SavedImport(batch=batch, result=result)


# --- Pasos compartidos con la cola --------------------------------------------

def check_file_size(path: Path, max_bytes: int) -> int:
    """D16: el tamaño se comprueba antes de leer el archivo."""
    size = path.stat().st_size
    if size > max_bytes:
        raise ImportRejected(msg("el archivo supera el tamaño máximo: {size} de {max} permitidos",
                                 size=_megabytes(size), max=_megabytes(max_bytes)))
    return size


def check_not_imported(session: Session, company_id: uuid.UUID, sha256: str,
                       allow_duplicate_file: bool) -> None:
    """D4: avisa si la empresa ya tiene este archivo en una carga activa.

    Bloquea (empresa, archivo) hasta el final de la transacción, para que dos
    peticiones a la vez no lo den las dos por nuevo.
    """
    lock_file_for_import(session, company_id, sha256)
    if not allow_duplicate_file:
        previous = _active_batch_with_file(session, company_id, sha256)
        if previous is not None:
            raise FileAlreadyImported(previous, session.get(Company, company_id).timezone)


def check_result(result: ImportResult, max_rows: int) -> None:
    """D16 y D17: demasiadas filas, o ninguna válida, impiden guardar las líneas."""
    rows = result.summary.rows_read
    if rows > max_rows:
        raise ImportRejected(msg("el archivo tiene {rows} filas; el máximo es {max}",
                                 rows=thousands(rows), max=thousands(max_rows)))
    if not result.lines:
        raise ImportRejected(msg("el archivo no tiene ninguna fila válida: no se ha guardado nada. "
                                 "Revisa los errores del informe"))


def new_batch(access: CompanyAccess, *, profile: ImportProfile, profile_id: uuid.UUID | None,
              path: Path, original_filename: str | None, sha256: str, size: int) -> ImportBatch:
    return ImportBatch(
        company_id=access.company_id,
        profile_id=profile_id,
        profile_snapshot=profile.model_dump(mode="json"),
        source_filename=original_filename or path.name,
        source_sha256=sha256,
        source_size_bytes=size,
        created_by=access.user_id,
    )


def batch_prefix(batch: ImportBatch) -> str:
    """Dónde están los archivos de una carga en el almacenamiento: {empresa}/{carga}/."""
    return f"{batch.company_id}/{batch.id}/"


def store_original(storage: Storage, batch: ImportBatch, path: Path) -> str:
    """Copia el archivo original de la carga (D15) y devuelve su prefijo."""
    prefix = batch_prefix(batch)
    # Nombre fijo: el nombre del usuario se guarda en la carga, nunca se usa como ruta.
    storage.save(f"{prefix}original{path.suffix.lower()}", path)
    return prefix


def discard_stored(storage: Storage, prefix: str) -> None:
    """Deshace store_original cuando la operación falla. Sin errores: ya hay uno."""
    try:
        storage.delete_prefix(prefix)
    except Exception:   # noqa: BLE001
        logger.warning("No se pudo borrar %s tras un error", storage.where(prefix))


@contextmanager
def open_original(storage: Storage, batch: ImportBatch) -> Iterator[Path]:
    """Una ruta local con el archivo original de una carga, mientras dura el bloque."""
    found = [key for key in storage.keys(batch_prefix(batch))
             if key.rsplit("/", 1)[-1].startswith("original")]
    if not found:
        raise FileNotFoundError(f"no está el archivo original de la carga {batch.id}")  # i18n: no (registros)
    with storage.local_copy(found[0]) as path:
        yield path


def write_result(session: Session, batch: ImportBatch, result: ImportResult,
                 *, with_lines: bool = True) -> None:
    """Guarda el resumen, las incidencias y, si se pide, las líneas de la carga."""
    write_summary(batch, result.summary)
    if with_lines:
        insert_lines(session, batch.company_id, batch.id, result.lines)
    insert_issues(session, batch.company_id, batch.id, result.issues)


def write_summary(batch: ImportBatch, summary: ImportSummary) -> None:
    # El nombre que dio el usuario, no el de la copia guardada que lee el trabajador.
    batch.summary = summary_to_json(dataclasses.replace(summary, file_name=batch.source_filename))


def locked_batch(session: Session, access: CompanyAccess, batch_id: uuid.UUID) -> ImportBatch:
    """La carga de la empresa del acceso, bloqueada hasta el final de la transacción.

    FOR UPDATE: si dos peticiones cambian la misma carga a la vez, la segunda
    espera y después ve el estado que dejó la primera.
    """
    batch = session.scalars(
        select(ImportBatch)
        .where(ImportBatch.id == batch_id, ImportBatch.company_id == access.company_id)
        .with_for_update()
        # Lo que dice la base de datos ahora, no lo que la sesión recuerda de antes.
        .execution_options(populate_existing=True)).first()
    if batch is None:
        raise BatchNotFound(msg("no existe la carga {batch} en esta empresa", batch=str(batch_id)))
    return batch


def delete_lines(session: Session, batch: ImportBatch) -> int:
    return session.execute(
        delete(ImportedLine)
        .where(ImportedLine.import_batch_id == batch.id, ImportedLine.company_id == batch.company_id)
    ).rowcount


def rewrite_lines(session: Session, batch: ImportBatch, *, without: Sequence[int] = (),
                  only: Sequence[int] | None = None, blank: Sequence[str] = ()) -> None:
    """Vuelve a escribir las líneas de una carga: sin las de `without` (D137), o con las columnas
    de `blank` vacías en las de `only` (D146). No hace commit.

    Las líneas no se modifican (tarea E2): sus totales los suma un disparador al insertarlas, y
    otro los borra todos al borrar cualquiera. Así que se apartan las que quedan, se borran
    todas y se vuelven a insertar: los totales salen solos."""
    columns = [c.name for c in ImportedLine.__table__.columns if c.name != "id"]
    assert set(blank) <= set(columns)
    kept = ", ".join(f"CASE WHEN id = ANY(:only) THEN NULL ELSE {name} END AS {name}"
                     if name in blank else name for name in columns)
    names = ", ".join(columns)
    here = {"batch": batch.id, "company": batch.company_id}
    session.execute(text("DROP TABLE IF EXISTS pg_temp.kept_lines"))
    session.execute(text(
        f"CREATE TEMP TABLE kept_lines ON COMMIT DROP AS SELECT {kept} FROM {ImportedLine.__tablename__} "
        "WHERE import_batch_id = :batch AND company_id = :company AND id <> ALL(:without)"),
        here | {"without": list(without)} | ({"only": list(only or [])} if blank else {}))
    delete_lines(session, batch)
    session.execute(text(f"INSERT INTO {ImportedLine.__tablename__} ({names}) "
                         f"SELECT {names} FROM pg_temp.kept_lines ORDER BY source_row_number, row_part"))
    session.execute(text("DROP TABLE pg_temp.kept_lines"))


def summary_of_lines(session: Session, batch: ImportBatch) -> dict[str, Any]:
    """El resumen de la carga con lo que se cuenta de sus líneas hecho otra vez, tras quitar
    algunas. Lo que dice del archivo (filas leídas, con errores…) no cambia."""
    summary = dict(batch.summary or {})
    rows = session.execute(
        select(ImportedLine.currency, ImportedLine.line_type, func.count(),
               func.sum(ImportedLine.amount),
               func.count().filter(ImportedLine.customer_ref.is_(None)),
               func.count().filter(ImportedLine.cost_amount.is_(None)),
               func.min(ImportedLine.transaction_date), func.max(ImportedLine.transaction_date))
        .where(ImportedLine.import_batch_id == batch.id, ImportedLine.company_id == batch.company_id)
        .group_by(ImportedLine.currency, ImportedLine.line_type)
        .order_by(ImportedLine.currency, ImportedLine.line_type)).all()
    counts: dict[str, int] = {}
    amounts: dict[str, dict[str, str]] = {}
    for currency, kind, lines, amount, *_rest in rows:
        counts[kind.value] = counts.get(kind.value, 0) + lines
        amounts.setdefault(currency, {})[kind.value] = str(amount)
    summary |= {
        "rows_imported": sum(counts.values()), "line_type_counts": counts,
        "amount_by_currency": amounts, "currencies": sorted(amounts),
        "lines_without_customer": sum(row[4] for row in rows),
        "first_transaction": min((row[6] for row in rows), default=None),
        "last_transaction": max((row[7] for row in rows), default=None)}
    if summary.get("lines_without_cost") is not None:
        summary["lines_without_cost"] = sum(row[5] for row in rows if row[1] in TYPES_WITH_COST)
    return _to_json(summary)


def delete_issues(session: Session, batch: ImportBatch) -> int:
    return session.execute(
        delete(ImportIssue)
        .where(ImportIssue.import_batch_id == batch.id, ImportIssue.company_id == batch.company_id)
    ).rowcount


def remove_original(storage: Storage | Path, batch: ImportBatch, action: str) -> bool:
    """Borra el archivo original. Si falla (disco o S3), avisa y devuelve False:
    quien llama tiene que reintentarlo."""
    storage = as_storage(storage)
    prefix = batch_prefix(batch)
    try:
        storage.delete_prefix(prefix)
    except Exception as exc:    # noqa: BLE001 — OSError en disco, ClientError en S3.
        logger.warning("Carga %s %s, pero no se pudo borrar su archivo original en %s; se "
                       "reintentará: %s", batch.id, action, storage.where(prefix), exc)
        return False
    return True


def file_lock_key(company_id: uuid.UUID, sha256: str) -> int:
    """Clave del bloqueo de PostgreSQL para (empresa, archivo): un entero de 64 bits."""
    digest = hashlib.sha256(company_id.bytes + bytes.fromhex(sha256)).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def lock_file_for_import(session: Session, company_id: uuid.UUID, sha256: str) -> None:
    """Impide que dos importaciones del mismo archivo en la misma empresa se solapen.

    Sin esto, dos peticiones simultáneas (un doble clic) comprobarían a la vez que
    el archivo es nuevo y lo guardarían dos veces. La segunda espera a que la
    primera termine y entonces ve su carga. El bloqueo se libera solo al terminar
    la transacción.
    """
    session.execute(text("SELECT pg_advisory_xact_lock(:key)"),
                    {"key": file_lock_key(company_id, sha256)})


def _active_batch_with_file(session: Session, company_id: uuid.UUID,
                            sha256: str) -> ImportBatch | None:
    return session.scalars(
        select(ImportBatch)
        .where(ImportBatch.company_id == company_id, ImportBatch.source_sha256 == sha256,
               ImportBatch.status.in_(ACTIVE_BATCH_STATUSES))
        .order_by(ImportBatch.created_at)
        .limit(1)).first()


def insert_lines(session: Session, company_id: uuid.UUID, batch_id: uuid.UUID,
                 lines: list[CanonicalLine]) -> None:
    columns = ["company_id", "import_batch_id", *_CANONICAL_FIELDS]
    _copy_rows(session, ImportedLine.__tablename__, columns, (
        (company_id, batch_id, *(getattr(line, name) for name in _CANONICAL_FIELDS))
        for line in lines))


def refresh_statistics(session: Session) -> None:
    """Pone al día lo que PostgreSQL sabe de las líneas, después de guardar una carga (T43).

    Él también lo hace, pero hasta un minuto después. Mientras, con una carga grande recién
    guardada elige planes pésimos: la evolución de clientes nuevos y recurrentes con Online
    Retail pasaba de 0,3 s a minutos. Mira una muestra: tarda lo mismo con más líneas."""
    session.execute(text(f"ANALYZE {ImportedLine.__tablename__}"))


def insert_issues(session: Session, company_id: uuid.UUID, batch_id: uuid.UUID,
                  issues: list[Issue]) -> None:
    columns = ["company_id", "import_batch_id", "level", "code", "message", "message_i18n",
               "source_row_number", "field"]
    _copy_rows(session, ImportIssue.__tablename__, columns, (
        (company_id, batch_id, issue.level, issue.code, issue.message, _json(i18n.dump(issue.message)),
         issue.row, issue.field)
        for issue in issues))


def _json(value: dict | None) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False)


def _copy_rows(session: Session, table: str, columns: list[str], rows) -> None:
    """Inserta filas con COPY, la vía de PostgreSQL para cargas masivas (decisión T6).

    Usa la misma conexión y la misma transacción que la sesión: si algo falla
    después, el rollback también deshace estas filas. Las restricciones de la
    tabla se comprueban igual que con INSERT.
    """
    driver_connection = session.connection().connection.driver_connection
    sql = f"COPY {table} ({', '.join(columns)}) FROM STDIN"
    with driver_connection.cursor() as cursor, cursor.copy(sql) as copy:
        for row in rows:
            copy.write_row(tuple(_plain(value) for value in row))


def _plain(value: Any) -> Any:
    # Los enums se escriben por su valor, como los guarda el ORM.
    return value.value if isinstance(value, Enum) else value


def get_batch(session: Session, *, access: CompanyAccess, batch_id: uuid.UUID) -> ImportBatch:
    """Una carga de la empresa del acceso. Requiere el permiso de consultar."""
    access.require(Permission.VIEW)
    batch = session.scalars(
        select(ImportBatch)
        .where(ImportBatch.id == batch_id, ImportBatch.company_id == access.company_id)
        .execution_options(populate_existing=True)).first()
    if batch is None:
        raise BatchNotFound(msg("no existe la carga {batch} en esta empresa", batch=str(batch_id)))
    return batch


def list_batches(session: Session, *, access: CompanyAccess, limit: int = 50,
                 after: str | None = None) -> Page[ImportBatch]:
    """Historial de cargas de la empresa, la más reciente primero, por páginas (tarea E7).

    `after` es el `next_cursor` de la página anterior.
    """
    access.require(Permission.VIEW)
    query = (select(ImportBatch)
             .where(ImportBatch.company_id == access.company_id)
             .order_by(ImportBatch.created_at.desc(), ImportBatch.id.desc())
             .limit(limit + 1)
             .execution_options(populate_existing=True))
    if after is not None:
        created_at, batch_id = _cursor_values(after, "batches", datetime.fromisoformat, uuid.UUID)
        query = query.where(tuple_(ImportBatch.created_at, ImportBatch.id) < (created_at, batch_id))
    batches = list(session.scalars(query))
    more, batches = len(batches) > limit, batches[:limit]
    last = batches[-1] if batches else None
    return Page(items=batches, next_cursor=encode_cursor(
        "batches", [last.created_at.isoformat(), str(last.id)]) if more else None)


def _issues_query(access: CompanyAccess, batch_id: uuid.UUID, level: Level | None):
    query = select(ImportIssue).where(ImportIssue.company_id == access.company_id,
                                      ImportIssue.import_batch_id == batch_id)
    return query if level is None else query.where(ImportIssue.level == level)


# Las incidencias de toda la carga (sin fila) van primero: la fila 0 no existe.
_ISSUE_ROW = func.coalesce(ImportIssue.source_row_number, 0)


def load_batch_issues(session: Session, *, access: CompanyAccess, batch_id: uuid.UUID,
                      level: Level | None = None) -> list[Issue]:
    """Todas las incidencias de una carga: primero las de toda la carga, después por fila.

    Requiere el permiso de consultar. Filtra siempre por la empresa del acceso:
    la carga de otra empresa no devuelve nada. Para la API, page_batch_issues.
    """
    return page_batch_issues(session, access=access, batch_id=batch_id, level=level,
                             limit=None).items


def page_batch_issues(session: Session, *, access: CompanyAccess, batch_id: uuid.UUID,
                      level: Level | None = None, limit: int | None = 100,
                      after: str | None = None) -> Page[Issue]:
    """Una página de incidencias de la carga, en el orden de load_batch_issues (tarea E7)."""
    access.require(Permission.VIEW)
    query = (_issues_query(access, batch_id, level)
             .order_by(_ISSUE_ROW, ImportIssue.id)
             .limit(None if limit is None else limit + 1))
    if after is not None:
        row, issue_id = _cursor_values(after, "issues", int, int)
        query = query.where(tuple_(_ISSUE_ROW, ImportIssue.id) > (row, issue_id))
    rows = list(session.scalars(query))
    more = limit is not None and len(rows) > limit
    rows = rows[:limit] if limit is not None else rows
    items = [Issue(level=i.level, code=i.code, message=i18n.load(i.message_i18n, i.message),
                   row=i.source_row_number, field=i.field) for i in rows]
    return Page(items=items, next_cursor=encode_cursor(
        "issues", [rows[-1].source_row_number or 0, rows[-1].id]) if more else None)


def _cursor_values(cursor: str, kind: str, *types) -> tuple:
    values = decode_cursor(cursor, kind)
    if len(values) != len(types):
        raise InvalidCursor()
    try:
        return tuple(convert(value) for convert, value in zip(types, values))
    except (TypeError, ValueError):
        raise InvalidCursor() from None


def count_batch_issues(session: Session, *, access: CompanyAccess, batch_id: uuid.UUID,
                       level: Level | None = None) -> int:
    access.require(Permission.VIEW)
    return session.scalar(select(func.count()).select_from(
        _issues_query(access, batch_id, level).subquery()))


def revert_batch(session: Session, *, access: CompanyAccess, batch_id: uuid.UUID) -> ImportBatch:
    """Deshace una carga confirmada sin afectar a ninguna otra (InsightFlow.md §6.7, D15).

    Desde este momento sus líneas no cuentan. Las líneas y el archivo original los
    borra después el trabajador (cleanup.py, tarea E4). La carga se conserva,
    marcada como revertida y con la fecha, junto con su resumen y sus incidencias:
    el historial sigue explicando qué se importó y cuándo se deshizo. Revertir una
    carga ya revertida no hace nada. Una carga sin confirmar no se revierte: se
    descarta. Requiere el permiso de importar. Hace commit.
    """
    access.require(Permission.REVERT)
    try:
        batch = locked_batch(session, access, batch_id)
        if batch.status is not BatchStatus.REVERTED:
            if batch.status is not BatchStatus.CONFIRMED:
                raise BatchNotReady(msg(
                    "la carga está {status}: solo se revierte una carga confirmada. Si aún no lo "
                    "está, descártala", status=msg(STATUS_LABELS[batch.status])))
            batch.status = BatchStatus.REVERTED
            batch.reverted_at = datetime.now(timezone.utc)
            activity.record(session, company_id=access.company_id, user_id=access.user_id,
                            action=Action.IMPORT_REVERTED, target=batch.source_filename)
            saved_results.forget(session, access.company_id)
        session.commit()
    except BaseException:
        session.rollback()
        raise
    return batch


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
    """Con un decimal. El separador y la unidad cambian con el idioma, así que van en el texto."""
    units, tenth = f"{size / (1024 * 1024):.1f}".split(".")
    return msg("{units},{tenth} MB", units=units, tenth=tenth)
