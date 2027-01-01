"""Las migraciones crean y destruyen el esquema, y coinciden con los modelos (tarea 2.2)."""

import json

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from app.db.migrations import downgrade, rebuild, upgrade
from app.models import Base

pytestmark = pytest.mark.db

TABLES = {
    "analysis_results","sales_targets","report_subscriptions","report_downloads","companies", "users", "company_memberships", "user_sessions",
          "import_profiles", "import_batches", "sales_lines", "import_issues",
          "sales_buckets", "sales_documents", "search_entries", "invitations", "password_resets",
          "two_factor", "recovery_codes", "login_challenges", "signups", "api_keys", "assistant_keys", "saved_views", "chart_notes", "activity_log", "alerts", "alert_reads", "alert_checks",
          "stock_snapshots", "stock_items",
          "benchmark_runs", "benchmark_results", "merged_codes", "dismissed_matches",
          "shop_connections", "supplier_lead_times", "alert_subscriptions"}


def user_tables(conn) -> set[str]:
    return set(inspect(conn).get_table_names()) - {"alembic_version"}


def test_migrations_build_and_remove_the_schema_from_scratch(engine):
    with engine.begin() as conn:
        rebuild(conn)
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


# La migración de los importes del resumen por moneda (D24, T37).
BEFORE_SUMMARY_BY_CURRENCY = "174259237041"


def old_batch(conn, currencies: list[str]) -> str:
    company = conn.execute(text("INSERT INTO companies (name) VALUES ('Migración') RETURNING id")).scalar_one()
    summary = {"rows_read": 2, "currencies": currencies,
               "amount_by_line_type": {"sale": "15.00", "return": "-2.00"}}
    return conn.execute(text(
        "INSERT INTO import_batches (company_id, profile_snapshot, source_filename, source_sha256, "
        "source_size_bytes, status, summary) VALUES (:company, '{}', 'a.csv', :sha, 1, 'pending_review', "
        "CAST(:summary AS jsonb)) RETURNING id"),
        {"company": company, "sha": "0" * 64, "summary": json.dumps(summary)}).scalar_one()


def test_old_summaries_get_their_amounts_by_currency(engine):
    with engine.connect() as conn:
        outer = conn.begin()
        try:
            downgrade(conn, BEFORE_SUMMARY_BY_CURRENCY)
            one = old_batch(conn, ["EUR"])
            mixed = old_batch(conn, ["EUR", "USD"])
            upgrade(conn)
            summary = {row.id: row.summary for row in conn.execute(
                text("SELECT id, summary FROM import_batches WHERE id IN (:a, :b)"), {"a": one, "b": mixed})}
        finally:
            outer.rollback()     # Deja la base de datos como estaba, en la última migración.

    # Con una moneda, sus importes eran de esa moneda.
    assert summary[one]["amount_by_currency"] == {"EUR": {"sale": "15.00", "return": "-2.00"}}
    # Con varias, la suma mezclaba monedas y no se puede separar: no se conserva.
    assert summary[mixed]["amount_by_currency"] == {}
    assert "amount_by_line_type" not in summary[one] and "amount_by_line_type" not in summary[mixed]
    assert summary[one]["rows_read"] == 2
