"""Base de datos de tests: se recrea al empezar y cada test se deshace al terminar.

- Al inicio de la sesión se borra el esquema de `insightflow_test` y se aplican
  todas las migraciones: los tests prueban el esquema que crean las migraciones,
  no el que deducen los modelos.
- Cada test trabaja dentro de una transacción que se deshace al final, así que
  los tests no dependen unos de otros.
"""

import hashlib
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.engine import create_db_engine
from app.db.migrations import claim_test_database, rebuild
from app.models import (Company, CompanyMembership, ImportBatch, ImportProfile, Role,
                        ImportedLine, User)
from app.services.access import CompanyAccess, require_access
from app.services.imports.canonical import LineType


@pytest.fixture(scope="session")
def engine() -> Engine:
    settings = get_settings()
    engine = create_db_engine(settings.test_database_url)
    try:
        # El candado se queda con esta conexión toda la sesión: mientras, las pruebas de
        # punta a punta no pueden reconstruir la base de datos (ni al revés).
        lock = engine.connect()
    except OperationalError as exc:
        pytest.fail(f"PostgreSQL no responde en {settings.postgres_host}:{settings.postgres_port}. "
                    f"Arráncalo con «docker compose up -d» desde la raíz del proyecto.\n{exc}")
    if not claim_test_database(lock):
        lock.close()
        pytest.fail("Las pruebas de punta a punta (npm run e2e) están usando la base de datos de "
                    f"tests ({settings.postgres_test_db}). Espera a que terminen o páralas.")
    with engine.begin() as conn:
        rebuild(conn)
    yield engine
    lock.close()
    engine.dispose()


@pytest.fixture
def db(engine) -> Session:
    with engine.connect() as conn:
        outer = conn.begin()
        # Cada commit o rollback del test actúa sobre un SAVEPOINT: la transacción
        # exterior se deshace siempre al final.
        session = Session(bind=conn, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            outer.rollback()


# --- Datos mínimos para los tests -------------------------------------------

@pytest.fixture
def make_company(db):
    def make(name: str = "Empresa A") -> Company:
        company = Company(name=name)
        db.add(company)
        db.flush()
        return company
    return make


@pytest.fixture
def make_profile(db):
    def make(company: Company, name: str = "Perfil") -> ImportProfile:
        profile = ImportProfile(company_id=company.id, name=name, definition={"name": name})
        db.add(profile)
        db.flush()
        return profile
    return make


@pytest.fixture
def make_batch(db):
    def make(company: Company, profile: ImportProfile | None = None,
             content: bytes = b"archivo") -> ImportBatch:
        batch = ImportBatch(
            company_id=company.id,
            profile_id=profile.id if profile else None,
            profile_snapshot={"name": "Perfil"},
            source_filename="ventas.csv",
            source_sha256=hashlib.sha256(content).hexdigest(),
            source_size_bytes=len(content),
            summary={"rows_read": 0},
        )
        db.add(batch)
        db.flush()
        return batch
    return make


@pytest.fixture
def make_line(db):
    def make(batch: ImportBatch, row: int = 2, **overrides) -> ImportedLine:
        values = {
            "company_id": batch.company_id,
            "import_batch_id": batch.id,
            "source_row_number": row,
            "transaction_date": datetime(2010, 12, 1, 8, 26, tzinfo=timezone.utc),
            "line_type": LineType.SALE,
            "amount": Decimal("15.3000"),
            "currency": "GBP",
        }
        values.update(overrides)
        line = ImportedLine(**values)
        db.add(line)
        db.flush()
        return line
    return make


@pytest.fixture
def make_user(db):
    def make(email: str = "dev@insightflow.local") -> User:
        user = User(email=email, display_name="Usuario de desarrollo")
        db.add(user)
        db.flush()
        return user
    return make


@pytest.fixture
def access_to(db):
    """Acceso a una empresa para un usuario nuevo con el rol indicado.

    Pasa por require_access, como pasará cualquier petición de la API.
    """
    def give(company: Company, role: Role = Role.OWNER) -> CompanyAccess:
        user = User(email=f"{role.value}-{uuid.uuid4().hex[:8]}@example.com",
                    display_name=f"Usuario {role.value}")
        db.add(user)
        db.flush()
        db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=role))
        db.flush()
        return require_access(db, user_id=user.id, company_id=company.id)
    return give


# --- Servidor compatible con S3 (tarea E10) -------------------------------------

@pytest.fixture(scope="session")
def s3_bucket():
    """Un bucket propio para la sesión de tests, que se borra al terminar."""
    from app.services.storage import S3Storage, s3_client

    settings = get_settings()
    client = s3_client(settings)
    bucket = f"insightflow-test-{uuid.uuid4().hex[:12]}"
    try:
        client.create_bucket(Bucket=bucket)
    except Exception as exc:        # noqa: BLE001 — cualquier fallo de conexión.
        pytest.fail(f"El servidor S3 no responde en {settings.s3_endpoint_url}. Arráncalo con "
                    f"«docker compose up -d» desde la raíz del proyecto.\n{exc}")
    yield client, bucket
    S3Storage(client, bucket).delete_prefix("")
    client.delete_bucket(Bucket=bucket)

