"""Seguridad a nivel de fila en PostgreSQL (etapa E, tarea E11).

Hasta ahora el aislamiento entre empresas dependía solo de que cada consulta
filtrara por empresa (probado ruta a ruta en tests/api/test_isolation.py). Ahora
la base de datos lo impone también: una petición de la API para una empresa
trabaja con el rol `insightflow_app` y la empresa en `app.company_id`, y las
políticas de cada tabla solo le dejan ver y escribir filas de esa empresa,
aunque una consulta olvide el filtro.

El trabajador y los scripts no entran en ninguna empresa: atienden a todas, con
el rol propietario de las tablas, al que las políticas no se aplican.
"""

import uuid
from decimal import Decimal
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.db.tenancy import APP_ROLE, enter_company, leave_company
from app.models.api_keys import ApiKey
from app.models import (AssistantKey, AnalysisResult, ReportDownload, ReportFrequency, ReportSubscription, SalesTarget, Company, ImportBatch, ImportIssue, Invitation, Role, SavedView, ViewScreen, ChartNote, ActivityLog, StockItem, StockSnapshot, Alert, AlertCheck, AlertRead,
                        CodeKind, DismissedMatch, MergedCode, SalesLine, AlertSubscription, ShopConnection, SupplierLeadTime)

pytestmark = pytest.mark.db

# Tablas con datos de una empresa y la columna que dice de cuál.
TENANT_TABLES = {
    "companies": "id",
    "company_memberships": "company_id",
    "import_profiles": "company_id",
    "import_batches": "company_id",
    "import_issues": "company_id",
    "sales_lines": "company_id",
    "sales_buckets": "company_id",
    "sales_documents": "company_id",
    "search_entries": "company_id",
    "invitations": "company_id",
    "analysis_results": "company_id",
    "sales_targets": "company_id",
    "report_subscriptions": "company_id",
    "report_downloads": "company_id",
    "api_keys": "company_id",
    "assistant_keys": "company_id",
    "saved_views": "company_id",
    "chart_notes": "company_id",
    "merged_codes": "company_id",
    "shop_connections": "company_id",
    "supplier_lead_times": "company_id",
    "alert_subscriptions": "company_id",
    "dismissed_matches": "company_id",
    "activity_log": "company_id",
    "alerts": "company_id",
    "alert_reads": "company_id",
    "alert_checks": "company_id",
    "stock_snapshots": "company_id",
    "stock_items": "company_id",
}


@pytest.fixture
def two_companies(db, make_company, make_profile, make_batch, make_line, access_to):
    """Dos empresas con una fila en cada tabla."""
    companies = []
    for name in ("Empresa A", "Empresa B"):
        company = make_company(name)
        member = access_to(company)                             # Miembro.
        db.add(ReportSubscription(company_id=company.id, user_id=member.user_id,
                                  frequency=ReportFrequency.WEEKLY, token=name))
        batch = make_batch(company, make_profile(company), content=name.encode())
        make_line(batch, document_id=f"F-{name[-1]}")           # Totales y documentos.
        db.add(ImportIssue(company_id=company.id, import_batch_id=batch.id, level="warning",
                           code="x", message="incidencia", source_row_number=2))
        db.add(Invitation(company_id=company.id, email=f"invitada-{name[-1].lower()}@example.com",
                          role=Role.READER, token_hash=name[-1] * 64,
                          expires_at=datetime(2030, 1, 1, tzinfo=timezone.utc)))
        db.add(AnalysisResult(company_id=company.id, key="x", fingerprint="x", payload="{}"))
        db.add(SalesTarget(company_id=company.id, month=date(2030, 1, 1), currency="EUR", amount=1))
        db.add(ApiKey(company_id=company.id, name="x", profile_id=batch.profile_id,
                      token_hash=name[-1].lower() * 64))
        db.add(AssistantKey(company_id=company.id, name="x", token_hash=name[-1].lower() * 64))
        view = SavedView(company_id=company.id, user_id=member.user_id, name="x",
                         screen=ViewScreen.PANEL, params={})
        db.add(view)
        db.flush()
        db.add(ReportDownload(company_id=company.id, user_id=member.user_id, view_id=view.id,
                              frequency=ReportFrequency.WEEKLY, token=f"d-{name}"))
        db.add(ChartNote(company_id=company.id, author_id=member.user_id, date_from=date(2030, 1, 1),
                         date_to=date(2030, 1, 1), text="x"))
        db.add(ActivityLog(company_id=company.id, user_id=member.user_id, action="note.created"))
        alert = Alert(company_id=company.id, kind="no_data", period=date(2030, 1, 1), data={})
        db.add(alert)
        db.flush()
        db.add(AlertRead(company_id=company.id, alert_id=alert.id, user_id=member.user_id))
        db.add(AlertCheck(company_id=company.id, batches="", checked_on=date(2030, 1, 1)))
        snapshot = StockSnapshot(company_id=company.id, snapshot_date=date(2030, 1, 1), filename="e.csv",
                                 currency="GBP", reading={})
        db.add(snapshot)
        db.flush()
        db.add(StockItem(snapshot_id=snapshot.id, company_id=company.id, store_key="none",
                         product_ref="A", quantity=Decimal("1")))
        db.add(MergedCode(company_id=company.id, kind=CodeKind.CUSTOMER, code="A", main_code="B", joined_to="B"))
        db.add(DismissedMatch(company_id=company.id, kind=CodeKind.CUSTOMER, code_a="A", code_b="B"))
        db.add(ShopConnection(company_id=company.id, platform="shopify", address="x", credentials="x",
                              orders_since=date(2026, 1, 1)))
        db.add(SupplierLeadTime(company_id=company.id, supplier_key="x", days=5))
        db.add(AlertSubscription(company_id=company.id, user_id=member.user_id, token=f"avisos-{name}"))
        db.flush()
        companies.append(company)
    return companies


def count(db, table: str) -> int:
    return db.execute(text(f"SELECT count(*) FROM {table}")).scalar()


def company_ids(db, table: str) -> set:
    column = TENANT_TABLES[table]
    return set(db.execute(text(f"SELECT DISTINCT {column} FROM {table}")).scalars())


@pytest.mark.parametrize("table", TENANT_TABLES)
def test_inside_a_company_a_query_without_filter_only_sees_that_company(db, two_companies, table):
    a, b = two_companies

    enter_company(db, a.id)

    assert company_ids(db, table) == {a.id}


@pytest.mark.parametrize("table", TENANT_TABLES)
def test_outside_any_company_the_owner_role_sees_everything(db, two_companies, table):
    a, b = two_companies
    assert {a.id, b.id} <= company_ids(db, table)


def test_the_app_role_without_a_company_sees_nothing(db, two_companies):
    # Si algo cambiara el rol sin decir la empresa, no se ve nada: falla cerrado.
    db.execute(text(f"SET LOCAL ROLE {APP_ROLE}"))
    assert {table: count(db, table) for table in TENANT_TABLES} == dict.fromkeys(TENANT_TABLES, 0)


def test_inside_a_company_rows_of_another_cannot_be_written(db, two_companies):
    a, b = two_companies
    batch_b = db.scalars(select(ImportBatch).where(ImportBatch.company_id == b.id)).one()
    enter_company(db, a.id)

    with pytest.raises(DBAPIError, match="row-level security"):
        with db.begin_nested():
            db.execute(text("INSERT INTO import_issues (company_id, import_batch_id, level, code, "
                            "message) VALUES (:c, :b, 'error', 'x', 'colada')"),
                       {"c": b.id, "b": batch_b.id})

    # Ni cambiar ni borrar: para la empresa A, esas filas no existen.
    assert db.execute(text("UPDATE companies SET name = 'otra' WHERE id = :b"), {"b": b.id}).rowcount == 0
    assert db.execute(text("DELETE FROM sales_lines WHERE company_id = :b"), {"b": b.id}).rowcount == 0


def test_the_company_survives_a_commit_and_ends_when_leaving(db, two_companies):
    a, b = two_companies
    enter_company(db, a.id)
    db.commit()                                     # Empieza otra transacción.
    assert company_ids(db, "sales_lines") == {a.id}

    leave_company(db)

    assert company_ids(db, "sales_lines") >= {a.id, b.id}


def test_the_company_survives_a_real_commit(engine):
    """Como en producción: commit de verdad, no el SAVEPOINT de la sesión `db`.

    Al liberar un SAVEPOINT, PostgreSQL conserva lo hecho con SET LOCAL, así que
    el test anterior pasaría aunque nada repitiera el rol. Tras un COMMIT real, solo
    el evento after_begin vuelve a entrar en la empresa. No escribe datos."""
    company_id = uuid.uuid4()
    with Session(engine) as session:
        enter_company(session, company_id)
        session.commit()

        role, company = session.execute(
            text("SELECT current_user, current_setting('app.company_id')")).one()

    assert (role, company) == (APP_ROLE, str(company_id))


def test_the_orm_is_filtered_too(db, two_companies):
    a, _ = two_companies
    enter_company(db, a.id)
    db.expire_all()
    assert {c.id for c in db.scalars(select(Company))} == {a.id}
    assert {line.company_id for line in db.scalars(select(SalesLine))} == {a.id}


def test_every_table_with_company_data_has_its_policy(db):
    """Una tabla nueva con `company_id` y sin política haría fallar este test."""
    inspector = inspect(db.connection())
    with_company = {t for t in inspector.get_table_names()
                    if "company_id" in {c["name"] for c in inspector.get_columns(t)}}
    assert with_company | {"companies"} == set(TENANT_TABLES)

    protected = set(db.execute(text(
        "SELECT c.relname FROM pg_class c JOIN pg_policy p ON p.polrelid = c.oid "
        "WHERE c.relrowsecurity AND p.polname = 'company_isolation'")).scalars())
    assert protected == set(TENANT_TABLES)
