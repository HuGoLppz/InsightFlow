"""Aceptación de la tarea 3.5: Online Retail completo por la API, sin bloquear la petición."""

import time
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func

from app.models import Role, SalesLine
from app.services.access import require_access
from app.services.imports.profiles import load_builtin_profile
from app.services.sales import counted_sales_lines
from app.worker import work_once

DATASET = Path(__file__).resolve().parents[2] / "sample-data" / "raw" / "Online Retail.xlsx"

pytestmark = [
    pytest.mark.db,
    pytest.mark.dataset,
    pytest.mark.skipif(not DATASET.exists(), reason=f"no se encuentra {DATASET}"),
]


def test_online_retail_is_uploaded_at_once_processed_reviewed_and_confirmed(
        client, db, dev_user, make_company, join, storage):
    company = make_company("Online Retail")
    join(dev_user, company, Role.OWNER)
    definition = load_builtin_profile("online_retail").model_dump(mode="json")
    profile_id = client.post(f"/companies/{company.id}/profiles", json=definition).json()["id"]
    url = f"/companies/{company.id}/imports"

    started = time.perf_counter()
    response = client.post(url, data={"profile_id": profile_id},
                           files={"file": ("Online Retail.xlsx", DATASET.read_bytes())})
    upload_seconds = time.perf_counter() - started

    # La petición no espera a la importación (unos 40 s): solo guarda el archivo.
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert upload_seconds < 10, f"la subida tardó {upload_seconds:.1f} s"
    batch_id = response.json()["id"]

    assert work_once(db, storage_dir=storage) is not None
    db.expire_all()
    batch = client.get(f"{url}/{batch_id}").json()
    issues = client.get(f"{url}/{batch_id}/issues", params={"limit": 1}).json()
    assert batch["status"] == "pending_review"
    assert batch["summary"]["rows_imported"] == 541_909
    assert issues["total"] == 6_668

    access = require_access(db, user_id=dev_user.id, company_id=company.id)
    counted_total = lambda: db.scalar(counted_sales_lines(access).with_only_columns(
        func.coalesce(func.sum(SalesLine.amount), 0)))
    assert counted_total() == 0                  # Pendiente de revisar: aún no cuenta.

    assert client.post(f"{url}/{batch_id}/confirm").json()["status"] == "confirmed"
    assert counted_total() == Decimal("9747747.9340")
