"""Varios trabajadores a la vez no toman la misma carga (T9).

A diferencia del resto de tests de base de datos, aquí hacen falta dos conexiones
reales y datos confirmados con commit, visibles para las dos. El test borra lo
que crea al terminar.
"""

import hashlib

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BatchStatus, Company, ImportBatch
from app.services.imports.queue import claim_next_batch

pytestmark = pytest.mark.db


@pytest.fixture
def two_queued_batches(engine):
    with Session(engine) as session:
        company = Company(name="Concurrencia")
        session.add(company)
        session.flush()
        batches = [ImportBatch(company_id=company.id, profile_snapshot={"name": "Perfil"},
                               source_filename=f"ventas_{n}.csv",
                               source_sha256=hashlib.sha256(bytes([n])).hexdigest(),
                               source_size_bytes=1)
                   for n in (1, 2)]
        session.add_all(batches)
        session.commit()
        ids = [b.id for b in batches]
        company_id = company.id
    yield ids
    with Session(engine) as session:
        session.delete(session.get(Company, company_id))     # En cascada, también las cargas.
        session.commit()


def test_a_second_worker_skips_the_batch_the_first_one_is_taking(engine, two_queued_batches):
    first, second = two_queued_batches
    with Session(engine) as worker_a, Session(engine) as worker_b:
        # El trabajador A tiene bloqueada la primera carga, a mitad de tomarla.
        worker_a.scalars(select(ImportBatch).where(ImportBatch.id == first).with_for_update()).one()

        # El B no espera a A ni toma la misma: pasa a la siguiente.
        claim = claim_next_batch(worker_b)
        assert claim.batch_id == second

        # Y si A la suelta sin tomarla, sigue en cola para el siguiente.
        worker_a.rollback()
        assert claim_next_batch(worker_b).batch_id == first

    with Session(engine) as session:
        statuses = session.scalars(select(ImportBatch.status).where(ImportBatch.id.in_([first, second])))
        assert set(statuses) == {BatchStatus.PROCESSING}
