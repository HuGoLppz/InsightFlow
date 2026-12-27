"""El trabajador aguanta que PostgreSQL (T42) o el almacén de archivos (T50) dejen de responder,
y deja las estadísticas al día al guardar una carga (T43).

Hacen falta conexiones y commits reales: la conexión se corta de verdad.
"""

import logging
from pathlib import Path

import pytest
from sqlalchemy import delete, text
from sqlalchemy.orm import Session

from app import worker
from app.core.config import get_settings
from app.db.engine import create_db_engine
from app.models import BatchStatus, BenchmarkRun, Company, CompanyMembership, ImportBatch, Role, User
from app.services.access import require_access
from app.services.imports import queue
from app.services.imports.profiles import load_builtin_profile
from app.services.storage import LocalStorage, StorageUnavailable

TPV_CASES = Path(__file__).resolve().parents[2] / "sample-data" / "examples" / "tpv_tienda_cases.csv"


def run(engine, storage, sleep):
    worker.run(engine, storage=storage, poll=2, max_processing=2, sleep=sleep)


def test_without_database_it_waits_longer_each_time_and_keeps_going(tmp_path, caplog):
    unreachable = create_db_engine(get_settings().test_database_url.set(host="127.0.0.1", port=1))
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        if len(waits) == 6:
            raise KeyboardInterrupt

    with caplog.at_level(logging.WARNING), pytest.raises(KeyboardInterrupt):
        run(unreachable, tmp_path, sleep)

    assert waits == [2, 4, 8, 16, 30, 30]
    assert "base de datos no responde" in caplog.text


def test_an_error_that_is_not_the_connection_still_stops_it(tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("un fallo del programa")

    monkeypatch.setattr(worker, "work_once", broken)
    with pytest.raises(RuntimeError):
        run(create_db_engine(get_settings().test_database_url), tmp_path, lambda seconds: None)


@pytest.fixture
def queued(engine, tmp_path):
    with Session(engine) as session:
        company, user = Company(name="Corte"), User(email="corte@tienda.example", display_name="Corte")
        session.add_all([company, user])
        session.flush()
        session.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.OWNER))
        session.flush()
        access = require_access(session, user_id=user.id, company_id=company.id)
        batch_id = queue.enqueue_import(session, access=access, path=TPV_CASES, storage=tmp_path,
                                        profile=load_builtin_profile("tpv_tienda")).id
        company_id, user_id = company.id, user.id
    yield batch_id
    with Session(engine) as session:
        session.delete(session.get(Company, company_id))
        session.delete(session.get(User, user_id))
        # El trabajador, sin nada en la cola, calcula también la comparación del mes (D115).
        session.execute(delete(BenchmarkRun))
        session.commit()


@pytest.mark.db
def test_a_connection_lost_while_importing_is_retried_and_not_a_failed_batch(
        engine, queued, tmp_path, monkeypatch):
    real, cut = queue.stream_import, []

    def cut_the_first_time(path, profile, writer, **options):
        if not cut:
            pid = writer.session.scalar(text("SELECT pg_backend_pid()"))
            with engine.connect() as other:     # Otra: la del trabajador sigue ocupada.
                other.execute(text("SELECT pg_terminate_backend(:pid, 5000)"), {"pid": pid})
            cut.append(pid)
        return real(path, profile, writer, **options)

    monkeypatch.setattr(queue, "stream_import", cut_the_first_time)
    seen = []

    def sleep(seconds):
        with Session(engine) as session:
            seen.append(session.get(ImportBatch, queued).status)
            if len(seen) == 2:          # Ya no queda nada en la cola.
                raise KeyboardInterrupt
            # Pasan los dos minutos sin latido (regla 4).
            session.execute(text("UPDATE import_batches SET heartbeat_at = now() - interval '3 minutes' "
                                 "WHERE id = :id"), {"id": queued})
            session.commit()

    with pytest.raises(KeyboardInterrupt):
        run(engine, tmp_path, sleep)

    assert cut and seen == [BatchStatus.PROCESSING, BatchStatus.PENDING_REVIEW]
    with Session(engine) as session:
        assert session.get(ImportBatch, queued).attempts == 2


@pytest.mark.db
def test_a_batch_waits_in_the_queue_while_the_storage_does_not_respond(engine, queued, tmp_path,
                                                                       caplog):
    class Down(LocalStorage):
        failures = 3        # Más que los intentos que tiene una carga.

        def keys(self, prefix):
            if self.failures:
                self.failures -= 1
                raise StorageUnavailable("el almacén de archivos no responde: conexión rechazada")
            return super().keys(prefix)

    waits, seen = [], []

    def sleep(seconds):
        waits.append(seconds)
        with Session(engine) as session:
            batch = session.get(ImportBatch, queued)
            seen.append((batch.status, batch.attempts))
        if len(waits) == 4:         # Ya no queda nada en la cola.
            raise KeyboardInterrupt

    with caplog.at_level(logging.WARNING), pytest.raises(KeyboardInterrupt):
        run(engine, Down(tmp_path), sleep)

    assert waits == [2, 4, 8, 2]
    assert seen == [(BatchStatus.QUEUED, 0)] * 3 + [(BatchStatus.PENDING_REVIEW, 1)]
    assert "almacén de archivos no responde" in caplog.text


@pytest.mark.db
def test_a_stored_batch_leaves_fresh_statistics(engine, queued, tmp_path):
    def analyzed():
        with engine.connect() as conn:
            conn.execute(text("SELECT pg_stat_clear_snapshot()"))
            return conn.scalar(text("SELECT analyze_count FROM pg_stat_user_tables "
                                    "WHERE relname = 'sales_lines'"))

    before = analyzed()
    with Session(engine) as session:
        worker.work_once(session, storage=tmp_path)
        session.execute(text("SELECT pg_stat_force_next_flush()"))
        session.commit()
        assert session.get(ImportBatch, queued).status is BatchStatus.PENDING_REVIEW

    assert analyzed() == before + 1
