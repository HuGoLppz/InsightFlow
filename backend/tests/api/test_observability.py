"""Observabilidad de la API (etapa E, tarea E1): identificador y tiempo de cada petición."""

import logging
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_session
from app.main import create_app
from app.models import BatchStatus

pytestmark = pytest.mark.db


def request_records(caplog):
    return [r for r in caplog.records if r.name == "insightflow.request"]


def test_every_response_carries_a_request_id(client):
    response = client.get("/health")
    assert uuid.UUID(response.headers["X-Request-ID"])


def test_a_valid_request_id_from_the_caller_is_kept(client):
    response = client.get("/health", headers={"X-Request-ID": "proxy-123_ab.c"})
    assert response.headers["X-Request-ID"] == "proxy-123_ab.c"


@pytest.mark.parametrize("bad", ["a" * 129, "con espacios", "comillas\"y;"])
def test_an_unsafe_request_id_is_replaced(client, bad):
    response = client.get("/health", headers={"X-Request-ID": bad})
    assert response.headers["X-Request-ID"] != bad
    assert uuid.UUID(response.headers["X-Request-ID"])


def test_each_request_is_logged_with_its_duration(client, caplog):
    caplog.set_level(logging.INFO, logger="insightflow.request")
    response = client.get("/health?x=1")

    [entry] = request_records(caplog)
    assert entry.method == "GET"
    assert entry.path == "/health"              # Sin la consulta: puede llevar datos.
    assert entry.status_code == 200
    assert entry.duration_ms >= 0
    assert entry.request_id == response.headers["X-Request-ID"]


def test_an_unexpected_error_is_logged_as_500(db, caplog):
    app = create_app()
    app.dependency_overrides[get_session] = lambda: db

    @app.get("/explota")
    def explode():
        raise RuntimeError("fallo de prueba")

    caplog.set_level(logging.INFO, logger="insightflow.request")
    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/explota").status_code == 500

    [entry] = request_records(caplog)
    assert entry.status_code == 500
    assert entry.levelno == logging.ERROR


# --- Estado de la cola en /health ---------------------------------------------

def test_health_reports_the_queue(client, db, make_company, make_profile, make_batch):
    company = make_company()
    profile = make_profile(company)
    old = make_batch(company, profile, content=b"a")
    old.created_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    make_batch(company, profile, content=b"b")
    stuck = make_batch(company, profile, content=b"c")
    stuck.status = BatchStatus.PROCESSING
    stuck.attempts = 1
    stuck.processing_started_at = datetime.now(timezone.utc) - timedelta(hours=1)
    stuck.heartbeat_at = datetime.now(timezone.utc) - timedelta(hours=1)
    undone = make_batch(company, profile, content=b"d")
    undone.status = BatchStatus.REVERTED
    undone.confirmed_at = undone.reverted_at = datetime.now(timezone.utc)
    db.flush()

    queue = client.get("/health").json()["queue"]

    assert queue["queued"] == 2
    assert queue["processing"] == 1
    assert queue["stalled"] == 1
    assert queue["pending_purge"] == 1          # Revertida, con líneas por borrar (tarea E4).
    assert 299 <= queue["oldest_queued_seconds"] < 400
