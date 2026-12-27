"""Tipos y reglas que garantiza la propia base de datos (tarea 2.2).

Las restricciones se comprueban en PostgreSQL y no solo en Python: así, ningún
error de programación ni ninguna consulta escrita a mano puede saltárselas.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError

from app.models import (Company, CompanyMembership, ImportBatch, ImportIssue, ImportProfile,
                        Invitation, Role, ImportedLine)
from app.services.imports.canonical import LineType
from app.services.imports.issues import Level
from app.services.imports.profiles import load_builtin_profile

pytestmark = pytest.mark.db


# --- Identificadores y tipos -------------------------------------------------

def test_ids_are_generated_by_the_database_as_uuid_v7(make_company):
    company = make_company()
    assert company.id.version == 7


def test_amounts_keep_four_decimals_and_dates_keep_utc(db, make_company, make_batch, make_line):
    batch = make_batch(make_company())
    moment = datetime(2011, 6, 14, 8, 37, tzinfo=timezone.utc)
    line = make_line(batch, amount=Decimal("0.0010"), unit_price=Decimal("0.0010"),
                     quantity=Decimal("1.500"), transaction_date=moment)
    db.expire_all()

    stored = db.get(ImportedLine, line.id)
    assert stored.amount == Decimal("0.0010")
    assert stored.unit_price == Decimal("0.0010")
    assert stored.quantity == Decimal("1.500")
    assert stored.transaction_date == moment
    assert stored.transaction_date.utcoffset() == timedelta(0)


@pytest.mark.parametrize("line_type", list(LineType))
def test_every_canonical_line_type_is_accepted(make_company, make_batch, make_line, line_type):
    line = make_line(make_batch(make_company()), line_type=line_type)
    assert line.line_type is line_type


def insert_raw_line(db, batch, **values) -> None:
    """Inserta una línea con SQL, sin pasar por las validaciones de Python.

    Con INSERT y no con UPDATE: las líneas no se pueden modificar (tarea E2).
    """
    row = {"line_type": "sale", "status": None} | values
    db.execute(text(
        "INSERT INTO sales_lines (company_id, import_batch_id, source_row_number, "
        "transaction_date, line_type, status, amount, currency) "
        "VALUES (:company, :batch, 2, now(), :line_type, :status, 1, 'EUR')"),
        {"company": batch.company_id, "batch": batch.id, **row})


def test_line_type_outside_the_vocabulary_is_rejected(db, make_company, make_batch):
    with pytest.raises(IntegrityError, match="line_type"):
        insert_raw_line(db, make_batch(make_company()), line_type="venta")


def test_status_outside_the_vocabulary_is_rejected(db, make_company, make_batch):
    with pytest.raises(IntegrityError, match="status"):
        insert_raw_line(db, make_batch(make_company()), status="Devuelto")


def test_currency_must_be_an_uppercase_iso_code(db, make_company, make_batch):
    batch = make_batch(make_company())
    with pytest.raises(IntegrityError, match="currency"):
        db.add(ImportedLine(company_id=batch.company_id, import_batch_id=batch.id, source_row_number=2,
                         transaction_date=datetime(2011, 1, 1, tzinfo=timezone.utc),
                         line_type=LineType.SALE, amount=Decimal("1"), currency="eur"))
        db.flush()


def test_discount_cannot_be_negative(make_company, make_batch, make_line):
    # D11: discount_amount es el descuento total de la línea, siempre en positivo.
    with pytest.raises(IntegrityError, match="discount"):
        make_line(make_batch(make_company()), discount_amount=Decimal("-1.00"))


def test_a_source_row_appears_only_once_per_batch(make_company, make_batch, make_line):
    batch = make_batch(make_company())
    make_line(batch, row=5)
    with pytest.raises(IntegrityError, match="source_row_number"):
        make_line(batch, row=5)


# --- Aislamiento entre empresas ----------------------------------------------

def test_a_sales_line_cannot_belong_to_a_company_other_than_its_batch(
        make_company, make_batch, make_line):
    company_a, company_b = make_company("A"), make_company("B")
    batch_of_a = make_batch(company_a)
    with pytest.raises(IntegrityError, match="import_batches"):
        make_line(batch_of_a, company_id=company_b.id)


def test_a_batch_cannot_use_a_profile_of_another_company(make_company, make_profile, make_batch):
    company_a, company_b = make_company("A"), make_company("B")
    profile_of_b = make_profile(company_b)
    with pytest.raises(IntegrityError, match="import_profiles"):
        make_batch(company_a, profile=profile_of_b)


def test_deleting_a_company_deletes_its_data_and_nothing_else(
        db, make_company, make_profile, make_batch, make_line):
    company_a, company_b = make_company("A"), make_company("B")
    for company in (company_a, company_b):
        make_line(make_batch(company, profile=make_profile(company)))

    db.execute(delete(Company).where(Company.id == company_a.id))

    for model in (ImportProfile, ImportBatch, ImportedLine):
        owners = set(db.scalars(select(model.company_id)))
        assert owners == {company_b.id}, model.__tablename__


# --- Perfiles y cargas -------------------------------------------------------

def test_a_profile_is_stored_as_json_and_loads_back_identical(db, make_company):
    original = load_builtin_profile("online_retail")
    record = ImportProfile(company_id=make_company().id, name=original.name,
                           definition=original.model_dump(mode="json"))
    db.add(record)
    db.flush()
    db.expire_all()

    stored = db.get(ImportProfile, record.id)
    assert type(original).model_validate(stored.definition) == original


def test_profile_names_are_unique_within_a_company_only(make_company, make_profile):
    company_a, company_b = make_company("A"), make_company("B")
    make_profile(company_a, name="TPV")
    make_profile(company_b, name="TPV")
    with pytest.raises(IntegrityError, match="name"):
        make_profile(company_a, name="TPV")


def test_a_profile_used_by_a_batch_cannot_be_deleted(db, make_company, make_profile, make_batch):
    # Trazabilidad (InsightFlow.md §12): la carga debe poder decir con qué perfil se hizo.
    company = make_company()
    profile = make_profile(company)
    make_batch(company, profile=profile)
    with pytest.raises(IntegrityError, match="import_batches"):
        db.execute(delete(ImportProfile).where(ImportProfile.id == profile.id))


def test_source_sha256_must_be_a_hex_digest(db, make_company, make_batch):
    batch = make_batch(make_company())
    with pytest.raises(IntegrityError, match="sha256"):
        db.execute(text("UPDATE import_batches SET source_sha256 = 'abc' WHERE id = :id"),
                   {"id": batch.id})


def test_a_reverted_batch_records_when_it_was_reverted(db, make_company, make_batch):
    batch = make_batch(make_company())
    with pytest.raises(IntegrityError, match="reverted"):
        db.execute(text("UPDATE import_batches SET status = 'reverted' WHERE id = :id"),
                   {"id": batch.id})


# --- Usuarios y permisos -----------------------------------------------------

def test_emails_are_stored_normalized_and_unique(make_user):
    make_user("ana@example.com")
    with pytest.raises(IntegrityError, match="email"):
        make_user("ana@example.com")


def test_an_email_with_uppercase_letters_is_rejected(make_user):
    # La aplicación normaliza el email antes de guardarlo; así «Ana@…» y «ana@…»
    # no pueden ser dos usuarios distintos.
    with pytest.raises(IntegrityError, match="email"):
        make_user("Ana@Example.com")


def _invitation(company, email="ana@example.com", token_hash="a" * 64):
    return Invitation(company_id=company.id, email=email, role=Role.READER, token_hash=token_hash,
                      expires_at=datetime(2030, 1, 1, tzinfo=timezone.utc))


@pytest.mark.parametrize("email, token_hash", [("Ana@Example.com", "a" * 64),
                                               ("sin-arroba", "a" * 64),
                                               ("ana@example.com", "enlace-en-claro")])
def test_an_invitation_keeps_a_normalized_email_and_only_a_hash(db, make_company, email,
                                                               token_hash):
    db.add(_invitation(make_company(), email=email, token_hash=token_hash))
    with pytest.raises(IntegrityError, match="email_normalized|token_hash_is_sha256"):
        db.flush()


def test_one_invitation_per_person_and_company(db, make_company):
    a, b = make_company("A"), make_company("B")
    db.add_all([_invitation(a), _invitation(b, token_hash="b" * 64)])     # En otra empresa, sí.
    db.flush()
    db.add(_invitation(a, token_hash="c" * 64))
    with pytest.raises(IntegrityError, match="uq_invitations_company_id_email"):
        db.flush()


def test_deleting_a_company_deletes_its_invitations(db, make_company):
    company = make_company()
    db.add(_invitation(company))
    db.flush()
    db.delete(company)
    db.flush()
    assert db.scalar(select(func.count()).select_from(Invitation)) == 0


def test_a_user_has_one_role_per_company(db, make_company, make_user):
    company, user = make_company(), make_user()
    db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.OWNER))
    db.flush()
    with pytest.raises(IntegrityError):
        db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.READER))
        db.flush()


def test_role_outside_the_vocabulary_is_rejected(db, make_company, make_user):
    company, user = make_company(), make_user()
    db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.ANALYST))
    db.flush()
    # Un valor corto: uno más largo que la columna lo rechazaría la longitud, no la regla.
    with pytest.raises(IntegrityError, match="role"):
        db.execute(text("UPDATE company_memberships SET role = 'jefe'"))


# --- Incidencias de una carga (tarea 2.4) ------------------------------------

def make_issue(db, batch, **overrides):
    values = {"company_id": batch.company_id, "import_batch_id": batch.id,
              "level": Level.WARNING, "code": "possible_duplicate",
              "message": "posible duplicado: coincide con la fila 2", "source_row_number": 3}
    values.update(overrides)
    issue = ImportIssue(**values)
    db.add(issue)
    db.flush()
    return issue


def test_an_issue_cannot_belong_to_a_company_other_than_its_batch(db, make_company, make_batch):
    batch_of_a = make_batch(make_company("A"))
    company_b = make_company("B")
    with pytest.raises(IntegrityError, match="import_batches"):
        make_issue(db, batch_of_a, company_id=company_b.id)


def test_issue_level_outside_the_vocabulary_is_rejected(db, make_company, make_batch):
    issue = make_issue(db, make_batch(make_company()))
    with pytest.raises(IntegrityError, match="level"):
        db.execute(text("UPDATE import_issues SET level = 'grave' WHERE id = :id"), {"id": issue.id})


def test_an_issue_may_have_no_row(db, make_company, make_batch):
    # Las notas del resumen (nivel información) se refieren a toda la carga.
    issue = make_issue(db, make_batch(make_company()), level=Level.INFO,
                       code="lines_without_customer", source_row_number=None)
    assert issue.source_row_number is None


def test_deleting_a_batch_deletes_its_issues(db, make_company, make_batch):
    batch = make_batch(make_company())
    make_issue(db, batch)
    db.execute(delete(ImportBatch).where(ImportBatch.id == batch.id))
    assert db.scalar(select(func.count()).select_from(ImportIssue)) == 0
