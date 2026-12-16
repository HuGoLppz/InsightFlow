"""Conexión a PostgreSQL."""

from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine, text

from app.core.config import get_settings


@dataclass(frozen=True, slots=True)
class ConnectionInfo:
    database: str
    timezone: str
    server_version: str


def create_db_engine(url: URL) -> Engine:
    # Cada sesión trabaja en UTC: las fechas se guardan en UTC (IMPORT_FORMAT.md §2.2)
    # y así PostgreSQL no las convierte a la zona del servidor al leerlas.
    return create_engine(
        url,
        connect_args={"options": "-c TimeZone=UTC"},
        pool_pre_ping=True,
    )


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
