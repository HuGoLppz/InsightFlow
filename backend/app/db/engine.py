"""Conexión a PostgreSQL."""

from dataclasses import dataclass

from sqlalchemy import URL, Engine, create_engine, text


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


def check_connection(engine: Engine) -> ConnectionInfo:
    with engine.connect() as conn:
        database, timezone, version = conn.execute(text(
            "SELECT current_database(), current_setting('TimeZone'), "
            "current_setting('server_version')")).one()
    return ConnectionInfo(database=database, timezone=timezone, server_version=version)
