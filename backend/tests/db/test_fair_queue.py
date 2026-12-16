"""Reparto de la cola entre empresas y cuotas por empresa (etapa E, tarea E6, D25).

- Una empresa procesa como mucho 2 importaciones a la vez.
- Una empresa tiene como mucho 10 importaciones sin terminar de procesar (en cola
  o procesándose); la siguiente subida se rechaza.
- Los trabajadores atienden a las empresas por turnos: la siguiente carga es la
  de la empresa con menos trabajo en marcha y, a igualdad, la más antigua.
"""

import hashlib
import itertools

import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.models import BatchStatus, ImportBatch
from app.services.imports.profiles import load_builtin_profile
from app.services.imports.queue import (MAX_PROCESSING_PER_COMPANY, MAX_UNFINISHED_PER_COMPANY,
                                        TooManyImports, claim_next_batch, enqueue_import)

pytestmark = pytest.mark.db

_counter = itertools.count()


@pytest.fixture
def queue_for(db, make_company):
    """Deja en cola `n` cargas de una empresa nueva, sin archivo, en orden de llegada."""
    def run(name: str, n: int) -> list[ImportBatch]:
        company = make_company(name)
        batches = []
        for _ in range(n):
            digest = hashlib.sha256(str(next(_counter)).encode()).hexdigest()
            batch = ImportBatch(company_id=company.id, profile_snapshot={"name": "Perfil"},
                                source_filename="ventas.csv", source_sha256=digest,
                                source_size_bytes=1)
            db.add(batch)
            db.flush()          # created_at distinto y creciente para cada una.
            batches.append(batch)
        db.commit()
        return batches
    return run


def claim_ids(db, times: int) -> list:
    claims = [claim_next_batch(db) for _ in range(times)]
    return [c.batch_id if c else None for c in claims]


def test_the_limits_are_the_approved_ones():
    assert (MAX_PROCESSING_PER_COMPANY, MAX_UNFINISHED_PER_COMPANY) == (2, 10)
    fields = Settings.model_fields
    assert (fields["import_max_processing_per_company"].default,
            fields["import_max_unfinished_per_company"].default) == (2, 10)


def test_the_processing_limit_can_be_configured(db, queue_for):
    a1, a2, a3 = queue_for("A", 3)
    assert [claim_next_batch(db, max_processing=3).batch_id for _ in range(3)] == \
        [a1.id, a2.id, a3.id]


def test_a_company_processes_at_most_two_imports_at_once(db, queue_for):
    a1, a2, _a3 = queue_for("A", 3)

    assert claim_ids(db, 3) == [a1.id, a2.id, None]


def test_a_finished_import_frees_a_slot(db, queue_for):
    a1, _a2, a3 = queue_for("A", 3)
    claim_ids(db, 2)

    db.get(ImportBatch, a1.id).status = BatchStatus.PENDING_REVIEW
    db.get(ImportBatch, a1.id).summary = {}
    db.commit()

    assert claim_ids(db, 1) == [a3.id]


def test_companies_take_turns(db, queue_for):
    a1, a2, a3, a4 = queue_for("A", 4)       # A subió cuatro archivos…
    b1, b2 = queue_for("B", 2)               # …y B, después, dos.

    order = claim_ids(db, 4)

    assert order == [a1.id, b1.id, a2.id, b2.id]
    assert a3.id not in order and a4.id not in order      # A ya tiene 2 en marcha.


def test_a_company_with_less_work_in_progress_goes_first(db, queue_for):
    a1, a2, _ = queue_for("A", 3)
    assert claim_ids(db, 1) == [a1.id]       # A tiene 1 en marcha.
    (b1,) = queue_for("B", 1)                # B llega después, sin nada en marcha.

    assert claim_ids(db, 2) == [b1.id, a2.id]


def test_a_company_cannot_have_more_than_ten_unfinished_imports(db, access_to, make_company,
                                                                tmp_path):
    access = access_to(make_company("Muchas subidas"))
    profile = load_builtin_profile("tpv_tienda")

    def upload(n: int):
        path = tmp_path / f"ventas_{n}.csv"
        path.write_text(f"archivo {n}\n", encoding="utf-8")
        return enqueue_import(db, access=access, path=path, profile=profile,
                              storage_dir=tmp_path / "storage")

    batches = [upload(n) for n in range(MAX_UNFINISHED_PER_COMPANY)]
    claim_next_batch(db)                     # Procesándose también cuenta.

    with pytest.raises(TooManyImports, match="10 importaciones"):
        upload(99)
    assert len(list((tmp_path / "storage").rglob("original.*"))) == MAX_UNFINISHED_PER_COMPANY
    stored = db.scalars(select(ImportBatch).where(ImportBatch.company_id == access.company_id)).all()
    assert len(stored) == MAX_UNFINISHED_PER_COMPANY

    # Cuando una termina de procesarse, se puede volver a subir.
    done = db.get(ImportBatch, batches[0].id)
    done.status, done.summary = BatchStatus.PENDING_REVIEW, {}
    db.commit()
    assert upload(100).status is BatchStatus.QUEUED


def test_the_quota_is_per_company(db, access_to, make_company, queue_for, tmp_path):
    queue_for("Llena", MAX_UNFINISHED_PER_COMPANY)
    other = access_to(make_company("Otra"))
    path = tmp_path / "ventas.csv"
    path.write_text("archivo\n", encoding="utf-8")

    batch = enqueue_import(db, access=other, path=path, profile=load_builtin_profile("tpv_tienda"),
                           storage_dir=tmp_path / "storage")
    assert batch.status is BatchStatus.QUEUED
