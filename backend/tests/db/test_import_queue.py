"""Cola de importaciones y revisión antes de confirmar (tarea 3.4, T9 y D20).

Ciclo de vida de una carga:

    en cola -> procesando -> pendiente de revisar -> confirmada -> revertida
                          \\-> fallida             \\-> descartada

Reglas aprobadas por el usuario para esta tarea:
1. Solo las cargas confirmadas cuentan en los análisis.
2. Descartar borra las líneas y el archivo, y conserva la carga como historial.
3. El aviso de archivo repetido (D4) cuenta también las cargas en cola, en proceso
   y pendientes de revisar.
4. Si el procesamiento se interrumpe, se reintenta una vez; a la segunda, fallida.
5. Las cargas pendientes de revisar no caducan.
"""

import logging
import random
import uuid
from pathlib import Path

import pytest
from sqlalchemy import func, select, text

from app.models import BatchStatus, Company, ImportBatch, ImportIssue, Role, SalesLine
from app.services.access import AccessDenied
from app.services.imports.persistence import (BatchNotFound, FileAlreadyImported, ImportRejected,
                                              load_batch_issues, revert_batch)
from app.services.imports.profile import ImportProfile
from app.services.imports.profiles import load_builtin_profile
from app.services.imports.queue import (MAX_ATTEMPTS, BatchNotReady, claim_next_batch,
                                        confirm_batch, discard_batch, enqueue_import,
                                        process_batch)
from app.services.imports import pipeline, queue
from app.services.imports.cleanup import purge_all
from app.services.imports.pipeline import transform_row
from app.services.sales import counted_sales_lines
from app.services.storage import LocalStorage
from app.worker import work_once

pytestmark = pytest.mark.db

EXAMPLES = Path(__file__).resolve().parents[2] / "sample-data" / "examples"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"
TPV_ROWS = 16
TPV_VALID_LINES = 9


@pytest.fixture
def storage(tmp_path) -> Path:
    return tmp_path / "storage"


@pytest.fixture
def owner(access_to, make_company):
    return access_to(make_company("Tienda Centro"))


@pytest.fixture
def enqueue(db, storage):
    def run(access, path=TPV_CASES, profile="tpv_tienda", **options):
        return enqueue_import(db, access=access, path=path, profile=load_builtin_profile(profile),
                              **{"storage": storage, **options})
    return run


@pytest.fixture
def processed(db, storage, enqueue):
    """Encola un archivo y lo procesa como lo haría el trabajador."""
    def run(access, **options):
        batch = enqueue(access, **options)
        claim = claim_next_batch(db)
        assert claim.batch_id == batch.id
        process_batch(db, claim, storage=storage)
        db.expire_all()
        return db.get(ImportBatch, batch.id)
    return run


def lines_of(db, batch) -> int:
    return db.scalar(select(func.count()).where(SalesLine.import_batch_id == batch.id))


def counted(db, access) -> int:
    return db.scalar(select(func.count()).select_from(counted_sales_lines(access).subquery()))


def original_file(storage, batch) -> Path:
    return storage / str(batch.company_id) / str(batch.id) / "original.csv"


def make_stale(db, batch_id, attempts) -> None:
    """Simula un trabajador que se cayó hace una hora a mitad de procesar la carga."""
    db.execute(text("UPDATE import_batches SET status = 'processing', attempts = :a, "
                    "processing_started_at = now() - interval '1 hour', "
                    "heartbeat_at = now() - interval '1 hour' WHERE id = :id"),
               {"a": attempts, "id": batch_id})


# --- Encolar ----------------------------------------------------------------

def test_enqueuing_stores_the_file_and_leaves_the_batch_waiting(db, owner, enqueue, storage):
    batch = enqueue(owner, original_filename="ventas_diciembre.csv")

    assert batch.status is BatchStatus.QUEUED
    assert batch.source_filename == "ventas_diciembre.csv"
    assert batch.created_by == owner.user_id
    assert batch.summary is None
    assert lines_of(db, batch) == 0
    assert original_file(storage, batch).read_bytes() == TPV_CASES.read_bytes()


class WatchedStorage(LocalStorage):
    """Llama a `on_save` justo antes de guardar cada archivo."""

    def __init__(self, root, on_save):
        super().__init__(root)
        self.on_save = on_save

    def save(self, key, source):
        self.on_save()
        super().save(key, source)


def test_the_file_is_stored_without_an_open_transaction(db, owner, enqueue, storage):
    # Subirlo a S3 puede tardar: mientras, ni conexión ocupada ni empresa bloqueada (T45).
    seen = []
    watched = WatchedStorage(storage, lambda: seen.append(db.in_transaction()))

    enqueue(owner, storage=watched)

    assert seen == [False]


def test_the_same_file_queued_while_storing_is_noticed_and_leaves_no_copy(db, owner, enqueue, storage):
    others = []
    watched = WatchedStorage(storage, lambda: others.append(enqueue(owner)))

    with pytest.raises(FileAlreadyImported):
        enqueue(owner, storage=watched)

    assert [p.parent.name for p in storage.rglob("original.csv")] == [str(others[0].id)]


def test_only_roles_that_can_import_may_enqueue(access_to, make_company, enqueue):
    reader = access_to(make_company(), Role.READER)
    with pytest.raises(AccessDenied, match="importar"):
        enqueue(reader)


def test_a_file_over_the_size_limit_is_rejected_before_queuing(db, owner, enqueue, storage):
    with pytest.raises(ImportRejected, match="tamaño"):
        enqueue(owner, max_bytes=100)
    assert db.scalar(select(func.count()).select_from(ImportBatch)) == 0
    assert not storage.exists()


@pytest.mark.parametrize("state", ["queued", "processing", "pending_review", "confirmed"])
def test_a_file_already_on_its_way_counts_as_imported(db, owner, enqueue, state):
    # Regla 3: el aviso de D4 salta aunque la primera carga aún no esté confirmada.
    first = enqueue(owner)
    db.execute(text("UPDATE import_batches SET status = CAST(:s AS varchar), summary = '{}', "
                    "confirmed_at = CASE WHEN CAST(:s AS varchar) = 'confirmed' THEN now() END, "
                    "processing_started_at = now(), heartbeat_at = now() WHERE id = :id"),
               {"s": state, "id": first.id})

    with pytest.raises(FileAlreadyImported) as error:
        enqueue(owner)
    assert error.value.previous_batch_id == first.id


def test_a_failed_or_discarded_file_can_be_queued_again(db, owner, enqueue, storage):
    first = enqueue(owner)
    discard_batch(db, access=owner, batch_id=first.id)
    assert enqueue(owner).status is BatchStatus.QUEUED


# --- Tomar trabajo de la cola -----------------------------------------------

def test_the_oldest_queued_batch_is_claimed_first(db, owner, access_to, make_company, enqueue,
                                                  tmp_path):
    first = enqueue(owner)
    copy = tmp_path / "otra.csv"
    copy.write_bytes(TPV_CASES.read_bytes())
    enqueue(access_to(make_company("Otra")), path=copy)

    claim = claim_next_batch(db)

    assert (claim.batch_id, claim.attempt) == (first.id, 1)
    db.expire_all()
    assert db.get(ImportBatch, first.id).status is BatchStatus.PROCESSING


def test_an_empty_queue_gives_nothing(db):
    assert claim_next_batch(db) is None


def test_a_batch_being_processed_is_not_claimed_again(db, owner, enqueue):
    enqueue(owner)
    claim_next_batch(db)
    assert claim_next_batch(db) is None


# --- Procesar ----------------------------------------------------------------

def test_a_processed_batch_waits_for_review_and_does_not_count_yet(db, owner, processed):
    batch = processed(owner)

    assert batch.status is BatchStatus.PENDING_REVIEW
    assert lines_of(db, batch) == TPV_VALID_LINES
    assert batch.summary["rows_read"] == TPV_ROWS
    assert any(i.level == "error" for i in load_batch_issues(db, access=owner, batch_id=batch.id))
    # Regla 1: sus líneas existen, pero no cuentan hasta confirmarla.
    assert counted(db, owner) == 0


def test_a_file_without_valid_rows_fails_and_keeps_the_reasons(db, owner, processed, tmp_path):
    bad = tmp_path / "todo_mal.csv"
    bad.write_text("InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n"
                   "536365,85123A,X,6,,2.55,17850,United Kingdom\n", encoding="utf-8")

    batch = processed(owner, path=bad, profile="online_retail")

    assert batch.status is BatchStatus.FAILED
    assert "ninguna fila válida" in batch.failure_reason
    assert lines_of(db, batch) == 0
    # Las incidencias explican por qué ninguna fila era válida.
    assert load_batch_issues(db, access=owner, batch_id=batch.id)


def test_an_unreadable_file_fails_with_the_reason(db, owner, processed, tmp_path):
    bad = tmp_path / "no_es_un_csv.csv"
    bad.write_text("esto no tiene las columnas del perfil\n", encoding="utf-8")

    batch = processed(owner, path=bad)

    assert batch.status is BatchStatus.FAILED
    assert batch.failure_reason


def test_a_file_over_the_row_limit_fails(db, owner, enqueue, storage):
    batch = enqueue(owner)
    process_batch(db, claim_next_batch(db), storage=storage, max_rows=10)

    db.expire_all()
    stored = db.get(ImportBatch, batch.id)
    assert stored.status is BatchStatus.FAILED
    assert "filas" in stored.failure_reason
    assert lines_of(db, stored) == 0


def test_the_worker_processes_one_batch_per_call(db, owner, enqueue, storage):
    batch = enqueue(owner)

    assert work_once(db, storage=storage) == batch.id
    db.expire_all()
    assert db.get(ImportBatch, batch.id).status is BatchStatus.PENDING_REVIEW
    assert work_once(db, storage=storage) is None


def test_the_worker_logs_each_batch_with_its_context(db, owner, enqueue, storage, caplog):
    caplog.set_level(logging.INFO, logger="insightflow.worker")
    batch = enqueue(owner)

    work_once(db, storage=storage)

    [entry] = [r for r in caplog.records if r.name == "insightflow.worker"]
    assert entry.batch_id == batch.id
    assert entry.attempt == 1
    assert entry.outcome == "pending_review"
    assert entry.duration_s >= 0


# --- Interrupciones (regla 4) ------------------------------------------------

def test_a_batch_left_half_processed_is_retried_once(db, owner, enqueue):
    batch = enqueue(owner)
    make_stale(db, batch.id, attempts=1)

    claim = claim_next_batch(db)

    assert (claim.batch_id, claim.attempt) == (batch.id, 2)


def test_a_batch_interrupted_twice_fails(db, owner, enqueue):
    batch = enqueue(owner)
    make_stale(db, batch.id, attempts=MAX_ATTEMPTS)

    assert claim_next_batch(db) is None
    db.expire_all()
    stored = db.get(ImportBatch, batch.id)
    assert stored.status is BatchStatus.FAILED
    assert "interrumpi" in stored.failure_reason


def test_a_batch_being_processed_right_now_is_left_alone(db, owner, enqueue):
    enqueue(owner)
    claim_next_batch(db)        # Acaba de empezar: no está abandonada.
    assert claim_next_batch(db) is None


def test_a_worker_that_lost_its_claim_does_not_overwrite_the_batch(db, owner, enqueue, storage):
    # Un trabajador lento cuya carga ya reintentó otro no debe guardar nada.
    batch = enqueue(owner)
    first = claim_next_batch(db)
    make_stale(db, batch.id, attempts=1)
    claim_next_batch(db)        # Otro trabajador la reintenta: intento 2.

    assert process_batch(db, first, storage=storage) is None
    db.expire_all()
    stored = db.get(ImportBatch, batch.id)
    assert (stored.status, stored.attempts) == (BatchStatus.PROCESSING, 2)
    assert lines_of(db, stored) == 0


# --- Escritura por bloques (etapa E, tarea E3) ----------------------------------

def issues_of(db, batch) -> list[tuple]:
    return list(db.execute(
        select(ImportIssue.level, ImportIssue.code, ImportIssue.source_row_number)
        .where(ImportIssue.import_batch_id == batch.id).order_by(ImportIssue.id)).all())


def test_writing_in_small_chunks_gives_the_same_batch(db, owner, enqueue, storage):
    whole = enqueue(owner)
    process_batch(db, claim_next_batch(db), storage=storage)
    chunked = enqueue(owner, allow_duplicate_file=True)

    assert process_batch(db, claim_next_batch(db), storage=storage,
                         chunk_rows=2) is BatchStatus.PENDING_REVIEW

    db.expire_all()
    whole, chunked = db.get(ImportBatch, whole.id), db.get(ImportBatch, chunked.id)
    assert lines_of(db, chunked) == lines_of(db, whole) == TPV_VALID_LINES
    assert issues_of(db, chunked) == issues_of(db, whole)
    assert chunked.summary == whole.summary


def test_a_retry_first_removes_what_the_interrupted_attempt_wrote(db, owner, enqueue, storage,
                                                                  make_line):
    batch = enqueue(owner)
    claim = claim_next_batch(db)
    # Lo que dejó un intento anterior que se cortó a mitad, en las mismas filas.
    make_line(db.get(ImportBatch, batch.id), row=3)
    make_line(db.get(ImportBatch, batch.id), row=4)
    db.commit()

    assert process_batch(db, claim, storage=storage, chunk_rows=2) is BatchStatus.PENDING_REVIEW
    assert lines_of(db, batch) == TPV_VALID_LINES


def test_a_worker_that_loses_its_batch_midway_stops_writing(db, owner, enqueue, storage,
                                                           monkeypatch):
    batch = enqueue(owner)
    claim = claim_next_batch(db)
    original = queue._BatchWriter.lines
    chunks = []

    def write_then_lose_the_batch(writer, lines):
        original(writer, lines)
        chunks.append(len(lines))
        if len(chunks) == 1:        # Otro trabajador retoma la carga tras el primer bloque.
            make_stale(db, batch.id, attempts=1)
            claim_next_batch(db)

    monkeypatch.setattr(queue._BatchWriter, "lines", write_then_lose_the_batch)

    assert process_batch(db, claim, storage=storage, chunk_rows=2) is None
    assert len(chunks) == 1
    db.expire_all()
    assert db.get(ImportBatch, batch.id).attempts == 2


def test_an_error_midway_leaves_no_lines_or_issues(db, owner, enqueue, storage, monkeypatch):
    batch = enqueue(owner)
    calls = []

    def fail_on_the_sixth_row(values, row, ctx):
        calls.append(row)
        if len(calls) == 6:
            raise RuntimeError("fallo de prueba")
        return transform_row(values, row, ctx)

    monkeypatch.setattr(pipeline, "transform_row", fail_on_the_sixth_row)

    assert process_batch(db, claim_next_batch(db), storage=storage,
                         chunk_rows=2) is BatchStatus.FAILED
    db.expire_all()
    stored = db.get(ImportBatch, batch.id)
    assert "inesperado" in stored.failure_reason
    assert lines_of(db, stored) == 0
    assert issues_of(db, stored) == []


def test_over_the_row_limit_nothing_is_kept(db, owner, enqueue, storage):
    batch = enqueue(owner)
    process_batch(db, claim_next_batch(db), storage=storage, max_rows=10, chunk_rows=2)

    db.expire_all()
    stored = db.get(ImportBatch, batch.id)
    assert stored.failure_reason.startswith(f"el archivo tiene {TPV_ROWS} filas")
    assert lines_of(db, stored) == 0
    assert issues_of(db, stored) == []


# --- Confirmar ---------------------------------------------------------------

def test_confirming_makes_the_lines_count(db, owner, processed):
    batch = processed(owner)

    confirmed = confirm_batch(db, access=owner, batch_id=batch.id)

    assert confirmed.status is BatchStatus.CONFIRMED
    assert confirmed.confirmed_at is not None
    assert counted(db, owner) == TPV_VALID_LINES


def test_confirming_twice_changes_nothing(db, owner, processed):
    batch = processed(owner)
    first = confirm_batch(db, access=owner, batch_id=batch.id).confirmed_at
    assert confirm_batch(db, access=owner, batch_id=batch.id).confirmed_at == first


def test_a_batch_that_is_not_ready_cannot_be_confirmed(db, owner, enqueue):
    batch = enqueue(owner)
    with pytest.raises(BatchNotReady, match="pendiente de revisar"):
        confirm_batch(db, access=owner, batch_id=batch.id)


def test_readers_cannot_confirm(db, owner, processed, access_to):
    batch = processed(owner)
    reader = access_to(db.get(Company, owner.company_id), Role.READER)
    with pytest.raises(AccessDenied):
        confirm_batch(db, access=reader, batch_id=batch.id)


def test_a_batch_of_another_company_cannot_be_confirmed(db, owner, processed, access_to, make_company):
    batch = processed(owner)
    with pytest.raises(BatchNotFound):
        confirm_batch(db, access=access_to(make_company("Otra")), batch_id=batch.id)


def test_only_confirmed_lines_of_the_company_count(db, owner, processed, access_to, make_company,
                                                   tmp_path):
    confirm_batch(db, access=owner, batch_id=processed(owner).id)
    other = access_to(make_company("Otra"))
    copy = tmp_path / "otra.csv"
    copy.write_bytes(TPV_CASES.read_bytes())
    confirm_batch(db, access=other, batch_id=processed(other, path=copy).id)

    assert counted(db, owner) == TPV_VALID_LINES


# --- Descartar (regla 2) -----------------------------------------------------

def test_discarding_deletes_lines_and_file_and_keeps_the_history(db, owner, processed, storage):
    batch = processed(owner)

    discarded = discard_batch(db, access=owner, batch_id=batch.id)
    purge_all(db, storage=storage)      # El borrado lo hace el trabajador (tarea E4).

    assert discarded.status is BatchStatus.DISCARDED
    assert discarded.discarded_at is not None
    assert lines_of(db, discarded) == 0
    assert not original_file(storage, discarded).exists()
    assert discarded.summary["rows_read"] == TPV_ROWS
    assert db.scalar(select(func.count()).where(ImportIssue.import_batch_id == batch.id)) > 0


@pytest.mark.parametrize("make", ["queued", "failed"])
def test_queued_and_failed_batches_can_be_discarded(db, owner, enqueue, storage, tmp_path, make):
    if make == "queued":
        batch = enqueue(owner)
    else:
        bad = tmp_path / "no_es_un_csv.csv"
        bad.write_text("nada\n", encoding="utf-8")
        batch = enqueue(owner, path=bad)
        process_batch(db, claim_next_batch(db), storage=storage)

    discarded = discard_batch(db, access=owner, batch_id=batch.id)

    assert discarded.status is BatchStatus.DISCARDED
    assert claim_next_batch(db) is None


def test_a_confirmed_batch_is_reverted_not_discarded(db, owner, processed, storage):
    batch = processed(owner)
    confirm_batch(db, access=owner, batch_id=batch.id)
    with pytest.raises(BatchNotReady, match="revi[eé]rtela|revertir"):
        discard_batch(db, access=owner, batch_id=batch.id)


def test_a_batch_being_processed_cannot_be_discarded(db, owner, enqueue, storage):
    batch = enqueue(owner)
    claim_next_batch(db)
    with pytest.raises(BatchNotReady):
        discard_batch(db, access=owner, batch_id=batch.id)


# --- Revertir solo lo confirmado ---------------------------------------------

def test_a_pending_batch_is_discarded_not_reverted(db, owner, processed, storage):
    batch = processed(owner)
    with pytest.raises(BatchNotReady, match="desc[aá]rt"):
        revert_batch(db, access=owner, batch_id=batch.id)


def test_confirming_and_then_reverting_stops_the_lines_counting(db, owner, processed, storage):
    batch = processed(owner)
    confirm_batch(db, access=owner, batch_id=batch.id)

    revert_batch(db, access=owner, batch_id=batch.id)

    assert counted(db, owner) == 0
    assert db.get(ImportBatch, batch.id).confirmed_at is not None    # El historial conserva la fecha.


def test_an_unknown_batch_is_not_found(db, owner, storage):
    with pytest.raises(BatchNotFound):
        discard_batch(db, access=owner, batch_id=uuid.uuid7())


# --- Lo que acepta el importador cabe en la base de datos -----------------------------------

def test_the_largest_accepted_values_can_be_stored_and_the_rest_are_row_errors(db, owner, storage,
                                                                               tmp_path):
    # COPY guarda la carga entera o nada: una celda que no cabe la haría fallar sin decir cuál.
    rng = random.Random(0)
    longest = "".join(chr(rng.randrange(0x20000, 0x2A000)) for _ in range(500))   # 4 bytes cada uno.
    path = tmp_path / "limites.csv"
    path.write_text("Fecha,Doc,Ref,Uds,Precio\n"
                    f"2025-06-14,{longest},R,99999999999.999,1\n"
                    "0002-01-01,T2,R,1,99999999999999.9999\n"
                    "9998-12-31,T3,R,1,2\n"
                    "2025-06-14,T4,R,8412345678905,2\n"
                    "2025-06-14,T\x005,R,1,2\n"
                    "0001-01-01,T6,R,1,2\n", encoding="utf-8")
    profile = ImportProfile.model_validate({
        "name": "Límites", "currency": "EUR", "timezone": "Europe/Berlin",
        "columns": {"transaction_date": "Fecha", "document_id": "Doc", "product_ref": "Ref",
                    "quantity": "Uds", "unit_price": "Precio"},
        "classification_rules": [{"line_type": "sale", "description": "Venta",
                                  "amount_sign": "positive"}]})
    batch = enqueue_import(db, access=owner, path=path, profile=profile, storage=storage)

    assert process_batch(db, claim_next_batch(db), storage=storage) is BatchStatus.PENDING_REVIEW

    summary = db.get(ImportBatch, batch.id).summary
    assert (summary["rows_imported"], summary["rows_with_errors"]) == (3, 3)
    assert lines_of(db, batch) == 3
