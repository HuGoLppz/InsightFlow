"""Varios trabajadores a la vez no toman la misma carga (T9).

A diferencia del resto de tests de base de datos, aquí hacen falta dos conexiones
reales y datos confirmados con commit, visibles para las dos. El test borra lo
que crea al terminar.
"""

import hashlib

import pytest
from sqlalchemy import Text, cast, func, select
from sqlalchemy.orm import Session

from app.models import BatchStatus, Company, ImportBatch
from app.services.imports import queue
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


@pytest.fixture
def two_companies_queued(engine):
    """Empresa A con dos cargas en cola (la más antigua) y empresa B con una."""
    with Session(engine) as session:
        a, b = Company(name="Concurrencia A"), Company(name="Concurrencia B")
        session.add_all([a, b])
        session.flush()
        ids = {}
        for n, company in enumerate([a, a, b], start=10):
            batch = ImportBatch(company_id=company.id, profile_snapshot={"name": "Perfil"},
                                source_filename=f"ventas_{n}.csv",
                                source_sha256=hashlib.sha256(bytes([n])).hexdigest(),
                                source_size_bytes=1)
            session.add(batch)
            session.flush()
            ids.setdefault(company.name[-1], []).append(batch.id)
        session.commit()
        company_ids = [a.id, b.id]
    yield ids, company_ids[0]
    with Session(engine) as session:
        for company_id in company_ids:
            session.delete(session.get(Company, company_id))
        session.commit()


def test_while_a_worker_claims_for_a_company_another_one_serves_the_next_company(
        engine, two_companies_queued):
    ids, company_a = two_companies_queued
    with Session(engine) as worker_a, Session(engine) as worker_b:
        # A está tomando una carga de la empresa A: tiene su bloqueo consultivo (D25).
        assert worker_a.scalar(select(func.pg_try_advisory_xact_lock(
            queue._CLAIM_LOCK, func.hashtext(cast(company_a, Text)))))

        # B no espera ni se salta la cuota: atiende a la empresa B.
        assert claim_next_batch(worker_b).batch_id == ids["B"][0]

        worker_a.rollback()
        assert claim_next_batch(worker_b).batch_id == ids["A"][0]
