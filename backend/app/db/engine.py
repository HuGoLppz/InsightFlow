"""Conexión a PostgreSQL."""

from dataclasses import dataclass
from functools import lru_cache

from typing import Any

from sqlalchemy import URL, Engine, create_engine, text

from app.core.config import Settings, get_settings


@dataclass(frozen=True, slots=True)
class ConnectionInfo:
    database: str
    timezone: str
    server_version: str


def engine_options(settings: Settings) -> dict[str, Any]:
    """Opciones del motor según la configuración (tarea E9).

    Pool: cada proceso abre como mucho DB_POOL_SIZE + DB_MAX_OVERFLOW conexiones.
    Con DB_PGBOUNCER, la aplicación se conecta a PgBouncer en modo transacción:
    cada transacción puede ir a una conexión distinta del servidor, así que no se
    usan sentencias preparadas en el servidor (fallan si el intermediario no las
    gestiona, como PgBouncer antes de la 1.21 o con max_prepared_statements = 0) ni
    parámetros de arranque, que no todos los intermediarios aceptan.
    """
    if settings.db_pgbouncer:
        connect_args: dict[str, Any] = {"prepare_threshold": None}
    else:
        # Cada sesión trabaja en UTC: las fechas se guardan en UTC (IMPORT_FORMAT.md
        # §2.2) y así PostgreSQL no las convierte a otra zona al leerlas. Con
        # PgBouncer lo garantiza la propia base de datos (migración 615319379bb8).
        connect_args = {"options": "-c TimeZone=UTC"}
    return {
        "connect_args": connect_args,
        "pool_pre_ping": True,
        # Un error de SQL se apunta en los registros: sin los valores, que pueden ser de clientes.
        "hide_parameters": True,
        "pool_size": settings.db_pool_size,
        "max_overflow": settings.db_max_overflow,
        "pool_timeout": settings.db_pool_timeout,
    }


def create_db_engine(url: URL, settings: Settings | None = None) -> Engine:
    return create_engine(url, **engine_options(settings or get_settings()))


@lru_cache
def get_engine() -> Engine:
    """La conexión a la base de datos de trabajo, compartida por toda la aplicación."""
    return create_db_engine(get_settings().database_url)


def check_connection(engine: Engine) -> ConnectionInfo:
    with engine.connect() as conn:
        database, timezone, version = conn.execute(text(
            "SELECT current_database(), current_setting('TimeZone'), "
            "current_setting('server_version')")).one()
    return ConnectionInfo(database=database, timezone=timezone, server_version=version)
