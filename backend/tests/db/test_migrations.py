"""Las migraciones crean y destruyen el esquema, y coinciden con los modelos (tarea 2.2)."""

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app.db.migrations import downgrade, upgrade
from app.models import Base

from tests.conftest import reset_schema

pytestmark = pytest.mark.db

TABLES = {"companies", "users", "company_memberships", "user_sessions",
          "import_profiles", "import_batches", "sales_lines", "import_issues",
          "sales_buckets", "sales_documents"}


def user_tables(conn) -> set[str]:
    return set(inspect(conn).get_table_names()) - {"alembic_version"}


def test_migrations_build_and_remove_the_schema_from_scratch(engine):
    with engine.begin() as conn:
        reset_schema(conn)

        upgrade(conn)
        assert user_tables(conn) == TABLES

        downgrade(conn)
        assert user_tables(conn) == set()

        # Se deja el esquema completo para el resto de tests.
        upgrade(conn)
        assert user_tables(conn) == TABLES


def test_models_and_migrations_describe_the_same_schema(engine):
    # Si alguien cambia un modelo sin crear la migración (o al revés), este test falla.
    with engine.connect() as conn:
        differences = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert differences == []
