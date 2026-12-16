"""Conexión a PostgreSQL (tarea 2.1).

Necesitan la base de datos levantada con `docker compose up -d`. Si no
responde, fallan con un mensaje que lo explica: no se omiten en silencio.
"""

import pytest
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.db.engine import check_connection, create_db_engine

pytestmark = pytest.mark.db


@pytest.fixture(scope="module")
def info():
    settings = get_settings()
    engine = create_db_engine(settings.test_database_url)
    try:
        return check_connection(engine)
    except OperationalError as exc:
        pytest.fail(f"PostgreSQL no responde en {settings.postgres_host}:{settings.postgres_port}. "
                    f"Arráncalo con «docker compose up -d» desde la raíz del proyecto.\n{exc}")
    finally:
        engine.dispose()


def test_tests_use_the_test_database(info):
    assert info.database == get_settings().postgres_test_db


def test_sessions_work_in_utc(info):
    # Las fechas se guardan en UTC (IMPORT_FORMAT.md §2.2); la sesión también trabaja en UTC
    # para que PostgreSQL no las convierta a otra zona al leerlas.
    assert info.timezone == "UTC"


def test_server_is_postgresql_18(info):
    assert info.server_version.split(".")[0] == "18"
