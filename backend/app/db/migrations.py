"""Aplicar migraciones de Alembic desde el código, sobre una conexión dada.

Lo usan los tests para construir su base de datos con las mismas migraciones
que se aplicarán en cualquier otro entorno.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection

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
