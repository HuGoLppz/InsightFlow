"""Borrado en segundo plano de las cargas revertidas o descartadas (etapa E, tarea E4).

Revertir o descartar solo cambia el estado de la carga: es inmediato y, desde ese
momento, sus líneas ya no cuentan (solo cuentan las confirmadas). Las líneas y el
archivo original los borra después el trabajador, por bloques, sin una
transacción larga dentro de la petición del usuario.
"""

import logging
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import BatchStatus, ImportBatch, ImportIssue, SalesLine
from app.services.imports.cleanup import purge_all, purge_next
from app.services.imports.persistence import revert_batch, save_import
from app.services.imports.profiles import load_builtin_profile
from app.services.imports.queue import claim_next_batch, discard_batch, enqueue_import, process_batch
from app.services.indicators import summary
from app.services.sales import counted_sales_lines
from app.worker import work_once

pytestmark = pytest.mark.db

EXAMPLES = Path(__file__).resolve().parents[2] / "sample-data" / "examples"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"
TPV_VALID_LINES = 9
NOW = datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def storage(tmp_path) -> Path:
    return tmp_path / "storage"


@pytest.fixture
def owner(access_to, make_company):
    return access_to(make_company("Tienda Centro"))


@pytest.fixture
def confirmed(db, owner, storage):
    def make():
        return save_import(db, access=owner, path=TPV_CASES, profile=load_builtin_profile("tpv_tienda"),
                           storage=storage, allow_duplicate_file=True).batch
    return make


def lines_of(db, batch) -> int:
    return db.scalar(select(func.count()).where(SalesLine.import_batch_id == batch.id))


def original_dir(storage, batch) -> Path:
    return storage / str(batch.company_id) / str(batch.id)


def stored(db, batch) -> ImportBatch:
    db.expire_all()
    return db.get(ImportBatch, batch.id)


def test_reverting_only_changes_the_status_and_the_lines_stop_counting_at_once(db, owner,
                                                                              confirmed, storage):
    batch = confirmed()

    reverted = revert_batch(db, access=owner, batch_id=batch.id)

    assert reverted.status is BatchStatus.REVERTED
    assert reverted.purged_at is None
    assert lines_of(db, batch) == TPV_VALID_LINES                 # Aún están…
    assert db.scalar(counted_sales_lines(owner).with_only_columns(func.count())) == 0  # …pero no cuentan.
    assert summary(db, access=owner, date_from=date(2025, 1, 1),
                   date_to=date(2025, 12, 31)).current.by_currency == []
    assert original_dir(storage, batch).exists()


def test_the_lines_are_deleted_in_chunks_and_then_the_file(db, owner, confirmed, storage):
    batch = confirmed()
    revert_batch(db, access=owner, batch_id=batch.id)

    assert purge_next(db, storage=storage, chunk_rows=4) == batch.id
    assert (lines_of(db, batch), stored(db, batch).purged_at) == (5, None)
    assert original_dir(storage, batch).exists()
    assert purge_next(db, storage=storage, chunk_rows=4) == batch.id
    assert purge_next(db, storage=storage, chunk_rows=4) == batch.id

    assert lines_of(db, batch) == 0
    assert stored(db, batch).purged_at is not None
    assert not original_dir(storage, batch).exists()
    assert purge_next(db, storage=storage, chunk_rows=4) is None


def test_the_history_is_kept(db, owner, confirmed, storage):
    batch = confirmed()
    summary_before = dict(batch.summary)
    issues_before = db.scalar(select(func.count()).where(ImportIssue.import_batch_id == batch.id))
    revert_batch(db, access=owner, batch_id=batch.id)

    purge_all(db, storage=storage)

    after = stored(db, batch)
    assert (after.status, after.summary) == (BatchStatus.REVERTED, summary_before)
    assert db.scalar(select(func.count()).where(ImportIssue.import_batch_id == batch.id)) == \
        issues_before


def test_discarded_batches_are_purged_too(db, owner, storage):
    queued = enqueue_import(db, access=owner, path=TPV_CASES,
                            profile=load_builtin_profile("tpv_tienda"), storage=storage)
    reviewed = enqueue_import(db, access=owner, path=TPV_CASES,
                              profile=load_builtin_profile("tpv_tienda"), storage=storage,
                              allow_duplicate_file=True)
    process_batch(db, claim_next_batch(db), storage=storage)       # La más antigua: queued.
    process_batch(db, claim_next_batch(db), storage=storage)
    for batch in (queued, reviewed):
        discard_batch(db, access=owner, batch_id=batch.id)

    purge_all(db, storage=storage)

    for batch in (queued, reviewed):
        assert lines_of(db, batch) == 0
        assert not original_dir(storage, batch).exists()
        assert stored(db, batch).purged_at is not None


def test_other_batches_are_untouched(db, owner, confirmed, storage):
    kept, reverted = confirmed(), confirmed()
    revert_batch(db, access=owner, batch_id=reverted.id)

    purge_all(db, storage=storage)

    assert lines_of(db, kept) == TPV_VALID_LINES
    assert original_dir(storage, kept).exists()
    assert stored(db, kept).status is BatchStatus.CONFIRMED


@pytest.fixture
def broken_disk():
    """El disco no deja borrar. Devuelve cómo arreglarlo."""
    def failing_rmtree(path, *args, **kwargs):
        raise PermissionError("archivo en uso")
    patch = pytest.MonkeyPatch()
    patch.setattr("app.services.storage.shutil.rmtree", failing_rmtree)
    yield patch.undo
    patch.undo()


def test_if_the_file_cannot_be_deleted_the_batch_stays_pending_and_is_retried(
        db, owner, confirmed, storage, broken_disk, caplog):
    batch = confirmed()
    revert_batch(db, access=owner, batch_id=batch.id)

    with caplog.at_level(logging.WARNING):
        assert purge_all(db, storage=storage, now=NOW) == 1         # No insiste sin parar.

    assert lines_of(db, batch) == 0
    assert stored(db, batch).purged_at is None                      # Aún falta el archivo.
    assert str(original_dir(storage, batch)) in caplog.text

    broken_disk()
    assert purge_next(db, storage=storage, now=NOW + timedelta(minutes=4)) is None
    assert purge_next(db, storage=storage, now=NOW + timedelta(minutes=5)) == batch.id
    assert stored(db, batch).purged_at is not None
    assert not original_dir(storage, batch).exists()


def test_a_file_that_cannot_be_deleted_does_not_hold_back_the_other_batches(
        db, owner, confirmed, storage, monkeypatch):
    stuck, other = confirmed(), confirmed()
    for batch in (stuck, other):
        revert_batch(db, access=owner, batch_id=batch.id)
    rmtree = shutil.rmtree

    def rmtree_except_stuck(path, *args, **kwargs):
        if str(stuck.id) in str(path):
            raise PermissionError("archivo en uso")
        return rmtree(path, *args, **kwargs)
    monkeypatch.setattr("app.services.storage.shutil.rmtree", rmtree_except_stuck)

    purge_all(db, storage=storage)

    assert stored(db, stuck).purged_at is None
    assert stored(db, other).purged_at is not None


def test_the_worker_imports_first_and_purges_when_there_is_nothing_to_import(db, owner,
                                                                             confirmed, storage):
    reverted = confirmed()
    revert_batch(db, access=owner, batch_id=reverted.id)
    queued = enqueue_import(db, access=owner, path=TPV_CASES,
                            profile=load_builtin_profile("tpv_tienda"), storage=storage,
                            allow_duplicate_file=True)

    assert work_once(db, storage=storage) == queued.id
    assert work_once(db, storage=storage) == reverted.id
    assert work_once(db, storage=storage) is None
    assert lines_of(db, reverted) == 0

