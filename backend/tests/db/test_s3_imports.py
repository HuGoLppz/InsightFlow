"""Importar con los archivos originales en S3 (etapa E, tarea E10).

El mismo recorrido que con el disco local: subir, procesar, confirmar, revertir
y borrar en segundo plano. El archivo original va y vuelve del servidor S3 de
docker-compose; el trabajador lo descarga a una carpeta temporal para leerlo.
"""

from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.models import BatchStatus, ImportBatch, SalesLine
from app.services.imports.cleanup import purge_all
from app.services.imports.persistence import batch_prefix, revert_batch
from app.services.imports.profiles import load_builtin_profile
from app.services.imports.queue import (claim_next_batch, confirm_batch, enqueue_import,
                                        process_batch)
from app.services.storage import S3Storage, storage_from_settings

pytestmark = [pytest.mark.db, pytest.mark.s3]

TPV_CASES = Path(__file__).resolve().parents[2] / "sample-data" / "examples" / "tpv_tienda_cases.csv"
TPV_VALID_LINES = 9


@pytest.fixture
def s3(s3_bucket):
    client, bucket = s3_bucket
    return S3Storage(client, bucket)


def test_an_import_goes_through_s3_from_upload_to_purge(db, access_to, make_company, s3):
    access = access_to(make_company("Tienda en S3"))

    batch = enqueue_import(db, access=access, path=TPV_CASES,
                           profile=load_builtin_profile("tpv_tienda"), storage=s3)
    prefix = batch_prefix(batch)
    assert s3.keys(prefix) == [f"{prefix}original.csv"]

    assert process_batch(db, claim_next_batch(db), storage=s3) is BatchStatus.PENDING_REVIEW
    confirm_batch(db, access=access, batch_id=batch.id)
    lines = select(func.count()).where(SalesLine.import_batch_id == batch.id)
    assert db.scalar(lines) == TPV_VALID_LINES

    revert_batch(db, access=access, batch_id=batch.id)
    purge_all(db, storage=s3)

    assert db.scalar(lines) == 0
    assert s3.keys(prefix) == []


def test_a_missing_original_fails_the_batch_with_a_reason(db, access_to, make_company, s3):
    access = access_to(make_company("Sin archivo"))
    batch = enqueue_import(db, access=access, path=TPV_CASES,
                           profile=load_builtin_profile("tpv_tienda"), storage=s3)
    s3.delete_prefix(batch_prefix(batch))           # Alguien lo borró del bucket.

    assert process_batch(db, claim_next_batch(db), storage=s3) is BatchStatus.FAILED
    db.expire_all()
    assert "no se encuentra el archivo original" in db.get(ImportBatch, batch.id).failure_reason


def test_the_settings_choose_s3(monkeypatch):
    settings = get_settings().model_copy(update={"storage_backend": "s3", "s3_bucket": "cubo"})
    storage = storage_from_settings(settings)
    assert isinstance(storage, S3Storage)
    assert storage.bucket == "cubo"
