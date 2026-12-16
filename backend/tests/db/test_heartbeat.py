"""Latido del trabajador (etapa E, tarea E5).

Mientras procesa una carga, el trabajador actualiza `heartbeat_at` cada 30
segundos desde un hilo aparte. Una carga se da por abandonada cuando lleva 2
minutos sin latido, no cuando lleva mucho tiempo procesándose: un archivo enorme
puede tardar lo que haga falta sin que otro trabajador lo retome a mitad.
"""

import logging
import threading
import time
from pathlib import Path

import pytest
from sqlalchemy import text

from app.models import BatchStatus, ImportBatch
from app.services.imports.profiles import load_builtin_profile
from app.services.imports.queue import (STALE_AFTER, Heartbeat, beat, claim_next_batch,
                                        enqueue_import)

pytestmark = pytest.mark.db

TPV_CASES = Path(__file__).resolve().parents[2] / "sample-data" / "examples" / "tpv_tienda_cases.csv"


@pytest.fixture
def queued(db, access_to, make_company, tmp_path):
    return enqueue_import(db, access=access_to(make_company()), path=TPV_CASES,
                          profile=load_builtin_profile("tpv_tienda"), storage_dir=tmp_path)


def set_times(db, batch_id, *, started: str, heartbeat: str) -> None:
    db.execute(text(f"UPDATE import_batches SET processing_started_at = now() - interval '{started}', "
                    f"heartbeat_at = now() - interval '{heartbeat}' WHERE id = :id"), {"id": batch_id})


def test_claiming_a_batch_gives_it_a_first_heartbeat(db, queued):
    claim_next_batch(db)
    db.expire_all()
    assert db.get(ImportBatch, queued.id).heartbeat_at is not None


def test_a_long_batch_with_a_recent_heartbeat_is_not_retaken(db, queued):
    claim_next_batch(db)
    set_times(db, queued.id, started="3 hours", heartbeat="10 seconds")

    assert claim_next_batch(db) is None


def test_a_batch_without_heartbeat_for_too_long_is_retaken(db, queued):
    claim_next_batch(db)
    set_times(db, queued.id, started="5 minutes", heartbeat="3 minutes")

    retaken = claim_next_batch(db)
    assert (retaken.batch_id, retaken.attempt) == (queued.id, 2)
    assert STALE_AFTER.total_seconds() == 120


def test_a_beat_renews_the_heartbeat_only_while_the_batch_is_ours(db, queued):
    claim = claim_next_batch(db)
    set_times(db, queued.id, started="1 minute", heartbeat="1 minute")

    assert beat(db, claim) is True
    db.expire_all()
    renewed = db.get(ImportBatch, queued.id).heartbeat_at
    assert db.scalar(text("SELECT now() - :t < interval '5 seconds'"), {"t": renewed})

    set_times(db, queued.id, started="5 minutes", heartbeat="3 minutes")
    claim_next_batch(db)                        # Otro trabajador la retoma: intento 2.
    assert beat(db, claim) is False


# --- El hilo del latido (sin base de datos) ---------------------------------------

def test_the_heartbeat_beats_until_the_work_ends():
    beats = []
    with Heartbeat(lambda: beats.append(time.monotonic()) or True, every=0.01):
        time.sleep(0.15)
    count = len(beats)
    time.sleep(0.05)

    assert count >= 3
    assert len(beats) == count                  # Parado al salir.
    assert not any(t.name == "heartbeat" for t in threading.enumerate())


def test_a_failing_beat_is_logged_and_the_heartbeat_keeps_trying(caplog):
    calls = []

    def flaky():
        calls.append(1)
        raise ConnectionError("base de datos caída")

    with caplog.at_level(logging.WARNING):
        with Heartbeat(flaky, every=0.01):
            time.sleep(0.1)

    assert len(calls) >= 2
    assert "base de datos caída" in caplog.text
