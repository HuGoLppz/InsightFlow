"""La petición y el trabajador no borran la misma empresa a la vez (D61, D92).

Como en test_queue_concurrency.py, hacen falta dos conexiones reales y datos confirmados con
commit, visibles para las dos. Cada test borra lo que crea al terminar.
"""

import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Event

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.db.tenancy import enter_company
from app.models import Company, CompanyMembership, ImportBatch, Role, User
from app.services import company_deletion, example_company
from app.services.access import require_access

pytestmark = pytest.mark.db

WAIT_S = 20


@pytest.fixture
def example(engine):
    """Una empresa de ejemplo con una carga y su propietario: (empresa, usuario)."""
    with Session(engine) as session:
        user = User(email="borrado-a-la-vez@example.com", display_name="Olga")
        company = Company(name="Borrado a la vez", is_example=True)
        session.add_all([user, company])
        session.flush()
        session.add_all([
            CompanyMembership(company_id=company.id, user_id=user.id, role=Role.OWNER),
            ImportBatch(company_id=company.id, profile_snapshot={"name": "Perfil"},
                        source_filename="ventas.csv", source_size_bytes=1,
                        source_sha256=hashlib.sha256(b"a la vez").hexdigest())])
        session.commit()
        ids = company.id, user.id
    yield ids
    with Session(engine) as session:
        session.execute(delete(ImportBatch).where(ImportBatch.company_id == ids[0]))
        session.execute(delete(Company).where(Company.id == ids[0]))
        session.execute(delete(User).where(User.id == ids[1]))
        session.commit()


class NoFiles:
    def delete_prefix(self, prefix):
        pass

    def where(self, prefix):
        return prefix


def wait_until_blocked_by(engine, pid: int) -> None:
    """Espera a que otra conexión esté parada por un bloqueo de `pid`."""
    limit = time.monotonic() + WAIT_S
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        while time.monotonic() < limit:
            if conn.scalar(text("SELECT count(*) FROM pg_stat_activity "
                                "WHERE :pid = ANY(pg_blocking_pids(pid))"), {"pid": pid}):
                return
            time.sleep(0.02)
    raise AssertionError("nadie ha llegado a esperar al trabajador")


def test_the_request_waits_for_the_worker_that_is_already_purging(engine, example):
    company_id, _ = example
    with Session(engine) as session:
        session.get(Company, company_id).delete_after = (
            datetime.now(timezone.utc) - timedelta(seconds=1))
        session.commit()
    worker_inside = Event()

    with (Session(engine) as worker, Session(engine) as request,
          ThreadPoolExecutor(max_workers=2) as pool):
        worker_pid = worker.scalar(select(func.pg_backend_pid()))

        class SlowFiles(NoFiles):
            """Para al trabajador antes de borrar la carga, hasta que la petición lo espere."""

            def delete_prefix(self, prefix):
                worker_inside.set()
                wait_until_blocked_by(engine, worker_pid)

        purging = pool.submit(company_deletion.purge_next_company, worker, storage=SlowFiles())
        assert worker_inside.wait(WAIT_S)
        enter_company(request, company_id)      # Como en la API.
        asking = pool.submit(company_deletion.purge_company, request, company_id=company_id,
                             storage=NoFiles())

        # Sin el bloqueo de la empresa, PostgreSQL corta a uno de los dos: «deadlock detected».
        asking.result(WAIT_S)
        assert purging.result(WAIT_S) == company_id

    with Session(engine) as session:
        assert session.get(Company, company_id) is None


def test_the_worker_skips_the_company_a_request_is_purging(engine, example):
    company_id, _ = example
    with Session(engine) as session:
        session.get(Company, company_id).delete_after = (
            datetime.now(timezone.utc) - timedelta(seconds=1))
        session.commit()
    taken_by_worker = []

    class WorkerArrives(NoFiles):
        def delete_prefix(self, prefix):
            with Session(engine) as worker:
                taken_by_worker.append(
                    company_deletion.purge_next_company(worker, storage=NoFiles()))

    with Session(engine) as request:
        enter_company(request, company_id)
        company_deletion.purge_company(request, company_id=company_id, storage=WorkerArrives())

    assert taken_by_worker == [None]
    with Session(engine) as session:
        assert session.get(Company, company_id) is None


def test_deleting_an_example_that_someone_else_just_deleted_ends_well(engine, example):
    company_id, user_id = example
    with Session(engine) as request, Session(engine) as other:
        access = require_access(request, user_id=user_id, company_id=company_id)
        request.commit()
        example_company.delete(other, access=access, storage=NoFiles())

        example_company.delete(request, access=access, storage=NoFiles())

        assert request.scalar(select(Company.id).where(Company.id == company_id)) is None
