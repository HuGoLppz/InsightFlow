"""Aceptación de la tarea 2.3: guardar Online Retail completo.

Necesita el archivo descargado y la base de datos levantada:

    pytest -m dataset
"""

import time
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import ImportIssue, SalesLine
from app.services.imports.persistence import save_import
from app.services.imports.profiles import load_builtin_profile

DATASET = Path(__file__).resolve().parents[2] / "sample-data" / "raw" / "Online Retail.xlsx"

pytestmark = [
    pytest.mark.dataset,
    pytest.mark.db,
    pytest.mark.skipif(not DATASET.exists(), reason=f"no se encuentra {DATASET}"),
]


def test_the_whole_file_is_saved_and_matches_the_import(access_to, db, make_company, tmp_path):
    company = make_company()

    started = time.perf_counter()
    saved = save_import(db, access=access_to(company), path=DATASET,
                        profile=load_builtin_profile("online_retail"),
                        storage_dir=tmp_path / "storage")
    elapsed = time.perf_counter() - started
    print(f"\nOnline Retail guardado en {elapsed:.1f} s")

    count, total = db.execute(
        select(func.count(), func.sum(SalesLine.amount))
        .where(SalesLine.import_batch_id == saved.batch.id)).one()
    assert count == 541_909
    # El mismo neto total que calcula el importador y que da la inspección.
    assert total == sum((line.amount for line in saved.result.lines), Decimal(0))
    assert total == Decimal("9747747.9340")

    issues = db.scalar(select(func.count())
                       .where(ImportIssue.import_batch_id == saved.batch.id))
    assert issues == len(saved.result.issues)
    print(f"{count:,} líneas y {issues:,} incidencias guardadas".replace(",", "."))
