"""Entorno de Alembic.

La conexión sale de una de dos fuentes:
- la que pasa el código (app.db.migrations, usado por los tests), o
- la base de datos de trabajo de .env, cuando se ejecuta `alembic` desde la terminal.
"""

from logging.config import fileConfig

from alembic import context

from app.core.config import get_settings
from app.db.engine import create_db_engine
from app.models import Base

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        run_migrations(connection)
        return

    engine = create_db_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            run_migrations(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise SystemExit("El modo offline (--sql) no está configurado en este proyecto.")

run_migrations_online()
