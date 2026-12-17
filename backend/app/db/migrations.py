"""Aplicar migraciones de Alembic desde el código, sobre una conexión dada.

Lo usan los tests para construir su base de datos con las mismas migraciones
que se aplicarán en cualquier otro entorno.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, text

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _config(connection: Connection) -> Config:
    config = Config(BACKEND_DIR / "alembic.ini")
    config.attributes["connection"] = connection
    # Sin esto, Alembic reconfiguraría el logging de quien lo llama (por ejemplo, pytest).
    config.attributes["configure_logger"] = False
    return config


def upgrade(connection: Connection, revision: str = "head") -> None:
    command.upgrade(_config(connection), revision)


def downgrade(connection: Connection, revision: str = "base") -> None:
    command.downgrade(_config(connection), revision)


def rebuild(connection: Connection) -> None:
    """Borra todo el esquema y lo vuelve a crear con las migraciones.

    Solo para la base de datos de tests: la usan pytest y las pruebas de punta a
    punta (scripts/e2e_backend.py) al empezar."""
    connection.execute(text("DROP SCHEMA public CASCADE"))
    connection.execute(text("CREATE SCHEMA public"))
    upgrade(connection)
