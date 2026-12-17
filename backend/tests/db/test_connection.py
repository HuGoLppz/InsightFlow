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


def test_the_database_itself_works_in_utc(engine):
    # Detrás de PgBouncer no se envía la zona horaria al conectar (tarea E9): la fija la
    # base de datos para cualquier conexión nueva, aunque el servidor tenga otra.
    from sqlalchemy import text

    from app.core.config import Settings
    from app.db.engine import create_db_engine as create

    with engine.connect() as conn:
        settings_of_db = conn.execute(text(
            "SELECT setconfig FROM pg_db_role_setting WHERE setrole = 0 AND setdatabase = "
            "(SELECT oid FROM pg_database WHERE datname = current_database())")).scalar()
    assert "TimeZone=UTC" in (settings_of_db or [])

    pgbouncer_mode = Settings(db_pgbouncer=True)
    plain = create(get_settings().test_database_url, pgbouncer_mode)
    try:
        assert check_connection(plain).timezone == "UTC"
    finally:
        plain.dispose()
