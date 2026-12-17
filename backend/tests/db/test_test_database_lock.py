"""Candado de la base de datos de tests (entrada 47).

pytest y las pruebas de punta a punta (scripts/e2e_backend.py) reconstruyen
insightflow_test al empezar. Si uno arranca mientras el otro la usa, le borra
las tablas a mitad de trabajo. Cada uno toma un candado de PostgreSQL mientras
dura; el segundo no lo consigue y se para con un mensaje.
"""

import pytest

from app.db.migrations import claim_test_database

pytestmark = pytest.mark.db


def test_while_pytest_runs_nobody_else_can_claim_the_test_database(engine):
    with engine.connect() as other:
        assert claim_test_database(other) is False
