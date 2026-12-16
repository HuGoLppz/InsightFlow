"""Revertir una carga completa (tarea 2.6, InsightFlow.md §6.7, D15)."""

import logging
import uuid
from datetime import timezone
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import BatchStatus, ImportBatch, SalesLine
from app.services.imports.persistence import (BatchNotFound, load_batch_issues, revert_batch,
                                              save_import)
from app.services.imports.profiles import load_builtin_profile

pytestmark = pytest.mark.db

EXAMPLES = Path(__file__).resolve().parents[2] / "sample-data" / "examples"
ONLINE_RETAIL_CASES = EXAMPLES / "online_retail_cases.csv"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"


@pytest.fixture
def storage(tmp_path) -> Path:
    return tmp_path / "storage"


@pytest.fixture
def import_file(access_to, db, storage):
    def run(company, path=TPV_CASES, profile="tpv_tienda"):
        return save_import(db, access=access_to(company), path=path,
                           profile=load_builtin_profile(profile), storage_dir=storage).batch
    return run


def lines_of(db, batch) -> int:
    return db.scalar(select(func.count()).where(SalesLine.import_batch_id == batch.id))


def original_file(storage, batch) -> Path:
    return storage / str(batch.company_id) / str(batch.id) / "original.csv"


def test_reverting_deletes_the_lines_and_keeps_the_batch_as_history(access_to, db, make_company, import_file,
                                                                    storage):
    company = make_company()
    batch = import_file(company)
    summary_before = dict(batch.summary)
    issues_before = load_batch_issues(db, access=access_to(company), batch_id=batch.id)

    reverted = revert_batch(db, access=access_to(company), batch_id=batch.id, storage_dir=storage)

    db.expire_all()
    stored = db.get(ImportBatch, batch.id)
    assert reverted.lines_deleted == 9
    assert lines_of(db, stored) == 0
    assert stored.status is BatchStatus.REVERTED
    assert stored.reverted_at is not None
    # El historial sigue explicando qué se importó y por qué faltaban filas.
    assert stored.summary == summary_before
    assert load_batch_issues(db, access=access_to(company), batch_id=batch.id) == issues_before


def test_reverting_deletes_the_original_file(access_to, db, make_company, import_file, storage):
    company = make_company()
    batch = import_file(company)
    assert original_file(storage, batch).exists()

    revert_batch(db, access=access_to(company), batch_id=batch.id, storage_dir=storage)
    assert not original_file(storage, batch).parent.exists()


def test_other_batches_are_untouched(access_to, db, make_company, import_file, storage):
    company_a, company_b = make_company("A"), make_company("B")
    to_revert = import_file(company_a)
    same_company = import_file(company_a, path=ONLINE_RETAIL_CASES, profile="online_retail")
    other_company = import_file(company_b)

    revert_batch(db, access=access_to(company_a), batch_id=to_revert.id, storage_dir=storage)

    for batch, lines in ((same_company, 13), (other_company, 9)):
        assert lines_of(db, batch) == lines
        assert db.get(ImportBatch, batch.id).status is BatchStatus.CONFIRMED
    assert original_file(storage, other_company).exists()


def test_reverting_twice_changes_nothing_the_second_time(access_to, db, make_company, import_file, storage):
    company = make_company()
    batch = import_file(company)
    first = revert_batch(db, access=access_to(company), batch_id=batch.id, storage_dir=storage)
    first_time = first.batch.reverted_at

    second = revert_batch(db, access=access_to(company), batch_id=batch.id, storage_dir=storage)
    assert second.lines_deleted == 0
    assert second.batch.reverted_at == first_time


def test_a_batch_of_another_company_cannot_be_reverted(access_to, db, make_company, import_file, storage):
    # Mismo error que una carga inexistente: no se revela que la carga existe.
    company_a, company_b = make_company("A"), make_company("B")
    batch_of_b = import_file(company_b)

    with pytest.raises(BatchNotFound):
        revert_batch(db, access=access_to(company_a), batch_id=batch_of_b.id, storage_dir=storage)
    assert lines_of(db, batch_of_b) == 9
    assert db.get(ImportBatch, batch_of_b.id).status is BatchStatus.CONFIRMED
    assert original_file(storage, batch_of_b).exists()


def test_an_unknown_batch_cannot_be_reverted(access_to, db, make_company, storage):
    with pytest.raises(BatchNotFound):
        revert_batch(db, access=access_to(make_company()), batch_id=uuid.uuid7(), storage_dir=storage)


def test_after_reverting_the_same_file_can_be_imported_again(access_to, db, make_company, import_file, storage):
    # Enlaza con la tarea 2.5: una carga revertida no cuenta como archivo ya importado.
    company = make_company()
    batch = import_file(company)
    revert_batch(db, access=access_to(company), batch_id=batch.id, storage_dir=storage)

    again = import_file(company)
    assert lines_of(db, again) == 9


def test_if_the_file_cannot_be_deleted_the_revert_stands_and_a_warning_is_logged(access_to, 
        db, make_company, import_file, storage, monkeypatch, caplog):
    # Las filas se pueden recuperar con un rollback; un archivo borrado no. Por eso
    # primero se confirma la reversión y después se borra el archivo.
    import app.services.imports.persistence as persistence
    company = make_company()
    batch = import_file(company)

    def failing_rmtree(path, *args, **kwargs):
        raise PermissionError("archivo en uso")
    monkeypatch.setattr(persistence.shutil, "rmtree", failing_rmtree)

    with caplog.at_level(logging.WARNING, logger=persistence.__name__):
        revert_batch(db, access=access_to(company), batch_id=batch.id, storage_dir=storage)

    assert db.get(ImportBatch, batch.id).status is BatchStatus.REVERTED
    assert lines_of(db, batch) == 0
    assert str(original_file(storage, batch).parent) in caplog.text


def test_reverted_at_is_stored_in_utc(access_to, db, make_company, import_file, storage):
    company = make_company()
    batch = import_file(company)
    reverted = revert_batch(db, access=access_to(company), batch_id=batch.id, storage_dir=storage)
    assert reverted.batch.reverted_at.utcoffset() == timezone.utc.utcoffset(None)
