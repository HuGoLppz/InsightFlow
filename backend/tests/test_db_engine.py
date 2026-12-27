"""Pool de conexiones configurable y modo PgBouncer (etapa E, tarea E9).

Cada proceso de la API o del trabajador abre como mucho
DB_POOL_SIZE + DB_MAX_OVERFLOW conexiones; con varios procesos, la suma tiene que
caber en las 100 que admite PostgreSQL. Detrás de PgBouncer en modo transacción
cada transacción puede ir a una conexión distinta del servidor: nada puede
depender de la sesión de la conexión.
"""

import pytest
from sqlalchemy import URL

from app.core.config import Settings
from app.db.engine import create_db_engine, engine_options

URL_ = URL.create("postgresql+psycopg", username="u", password="p", host="h", database="d")


@pytest.fixture(autouse=True)
def without_db_environment(monkeypatch):
    # Estos tests comprueban los valores por defecto: que no los cambie el entorno
    # (por ejemplo, al pasar la suite por PgBouncer con DB_PGBOUNCER=true).
    for name in ("DB_POOL_SIZE", "DB_MAX_OVERFLOW", "DB_POOL_TIMEOUT", "DB_PGBOUNCER"):
        monkeypatch.delenv(name, raising=False)


def settings(**values) -> Settings:
    base = dict(postgres_user="u", postgres_password="p", postgres_db="d", postgres_test_db="t")
    return Settings(_env_file=None, **(base | values))


def test_the_defaults_keep_the_previous_pool():
    defaults = settings()
    assert (defaults.db_pool_size, defaults.db_max_overflow, defaults.db_pool_timeout,
            defaults.db_pgbouncer) == (5, 10, 30, False)


def test_the_pool_takes_its_size_from_the_settings():
    engine = create_db_engine(URL_, settings(db_pool_size=3, db_max_overflow=2, db_pool_timeout=7))

    assert (engine.pool.size(), engine.pool._max_overflow, engine.pool._timeout) == (3, 2, 7)


def test_by_default_the_session_is_set_to_utc_when_connecting():
    connect_args = engine_options(settings())["connect_args"]
    assert connect_args == {"options": "-c TimeZone=UTC"}


def test_a_database_error_does_not_say_the_values_it_was_working_with():
    assert engine_options(settings())["hide_parameters"] is True


def test_behind_pgbouncer_nothing_depends_on_the_connection():
    connect_args = engine_options(settings(db_pgbouncer=True))["connect_args"]

    # Sin sentencias preparadas en el servidor: la siguiente transacción puede ir a
    # otra conexión que no las tiene.
    assert connect_args["prepare_threshold"] is None
    # Sin parámetros de arranque, que no todos los intermediarios aceptan: la zona
    # horaria UTC la fija la base de datos (migración 615319379bb8).
    assert "options" not in connect_args
