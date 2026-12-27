"""Guardar una importación como carga (tarea 2.3, decisiones D15, D16 y D17)."""

import dataclasses
import hashlib
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.models import BatchStatus, ImportBatch, SalesBucket, SalesLine
from app.services.imports.canonical import CanonicalLine
from app.services.imports.issues import Level
from app.services.imports.persistence import (FileAlreadyImported, ImportRejected,
                                              file_lock_key, load_batch_issues,
                                              lock_file_for_import, revert_batch,
                                              save_import)
from app.services.imports.profile import load_profile
from app.services.imports.profiles import load_builtin_profile

pytestmark = pytest.mark.db

EXAMPLES = Path(__file__).resolve().parents[2] / "sample-data" / "examples"
ONLINE_RETAIL_CASES = EXAMPLES / "online_retail_cases.csv"
TPV_CASES = EXAMPLES / "tpv_tienda_cases.csv"
COST_CASES = EXAMPLES / "tienda_costes_cases.csv"
COST_PROFILE = Path(__file__).resolve().parents[1] / "fixtures" / "tienda_costes_profile.json"


@pytest.fixture
def storage(tmp_path) -> Path:
    return tmp_path / "storage"


def batches_of(db, company) -> list[ImportBatch]:
    return list(db.scalars(select(ImportBatch).where(ImportBatch.company_id == company.id)))


def stored_files(storage: Path) -> list[Path]:
    return [p for p in storage.rglob("*") if p.is_file()] if storage.exists() else []


# --- Lo que se guarda --------------------------------------------------------

def test_valid_lines_are_saved_in_one_batch_and_rows_with_errors_are_not(access_to, db, make_company, storage):
    # D17: se guardan las filas válidas aunque el archivo tenga filas con error.
    company = make_company()
    saved = save_import(db, access=access_to(company), path=ONLINE_RETAIL_CASES,
                        profile=load_builtin_profile("online_retail"), storage=storage)

    summary = saved.result.summary
    assert summary.rows_read == 16
    assert summary.rows_with_errors == 3
    assert [b.id for b in batches_of(db, company)] == [saved.batch.id]
    assert saved.batch.status is BatchStatus.CONFIRMED
    line_count = db.scalar(select(func.count()).where(SalesLine.import_batch_id == saved.batch.id))
    assert line_count == summary.rows_imported == 13


@pytest.mark.parametrize("path, profile", [
    # El perfil del TPV ejercita impuestos, descuentos, estados y signos forzados.
    (TPV_CASES, load_builtin_profile("tpv_tienda")),
    (COST_CASES, load_profile(COST_PROFILE)),
])
def test_saved_lines_are_exactly_the_canonical_lines(access_to, db, make_company, storage, path,
                                                     profile):
    company = make_company()
    saved = save_import(db, access=access_to(company), path=path, profile=profile, storage=storage)
    db.expire_all()

    names = [f.name for f in dataclasses.fields(CanonicalLine)]
    stored = db.scalars(select(SalesLine).where(SalesLine.import_batch_id == saved.batch.id)
                        .order_by(SalesLine.source_row_number))
    as_saved = [tuple(getattr(line, n) for n in names) for line in stored]
    expected = [tuple(getattr(line, n) for n in names) for line in saved.result.lines]
    assert as_saved == expected
    owners = set(db.scalars(select(SalesLine.company_id)
                            .where(SalesLine.import_batch_id == saved.batch.id)))
    assert owners == {company.id}


def test_the_totals_of_a_file_with_costs(access_to, db, make_company, storage):
    # D79. Ventas netas: 100 + 15 − 10 + 18 − 5 + 0 − 10 = 108. De ellas traen coste 75
    # (100 − 10 − 5 + 0 − 10), que costaron 40 − 4 + 0 + 2,50 − 4 = 34,50.
    company = make_company()
    saved = save_import(db, access=access_to(company), path=COST_CASES,
                        profile=load_profile(COST_PROFILE), storage=storage)

    assert db.execute(select(func.sum(SalesBucket.net_amount),
                             func.sum(SalesBucket.costed_net_amount),
                             func.sum(SalesBucket.cost_amount),
                             func.sum(SalesBucket.costed_line_count))
                      .where(SalesBucket.import_batch_id == saved.batch.id)).one() == \
        (Decimal("108"), Decimal("75"), Decimal("34.5"), 5)
    assert saved.batch.summary["lines_without_cost"] == 2


def test_every_canonical_field_has_a_column():
    # Si el modelo canónico gana un campo, sales_lines también tiene que tenerlo.
    columns = set(SalesLine.__table__.columns.keys())
    assert {f.name for f in dataclasses.fields(CanonicalLine)} <= columns


def test_the_batch_records_file_profile_and_summary(access_to, db, make_company, storage):
    company = make_company()
    profile = load_builtin_profile("online_retail")
    saved = save_import(db, access=access_to(company), path=ONLINE_RETAIL_CASES,
                        profile=profile, storage=storage)
    db.expire_all()
    batch = db.get(ImportBatch, saved.batch.id)

    content = ONLINE_RETAIL_CASES.read_bytes()
    assert batch.source_filename == "online_retail_cases.csv"
    assert batch.source_sha256 == hashlib.sha256(content).hexdigest()
    assert batch.source_size_bytes == len(content)
    # Copia exacta del perfil: la carga sigue explicándose aunque el perfil cambie.
    assert type(profile).model_validate(batch.profile_snapshot) == profile
    assert batch.summary["rows_read"] == 16
    # Importes como texto, para no perder precisión en JSON.
    gbp = saved.result.summary.amount_by_currency["GBP"]
    assert {t: Decimal(v) for t, v in batch.summary["amount_by_currency"]["GBP"].items()} == gbp
    assert all(isinstance(v, str) for v in batch.summary["amount_by_currency"]["GBP"].values())


def test_the_original_file_is_stored_under_company_and_batch(access_to, db, make_company, storage):
    # D15: storage/{empresa}/{carga}/
    company = make_company()
    saved = save_import(db, access=access_to(company), path=TPV_CASES,
                        profile=load_builtin_profile("tpv_tienda"), storage=storage)

    stored = storage / str(company.id) / str(saved.batch.id) / "original.csv"
    assert stored_files(storage) == [stored]
    assert stored.read_bytes() == TPV_CASES.read_bytes()


def test_the_original_file_name_is_kept_when_importing_a_temporary_copy(access_to, 
        db, make_company, storage, tmp_path):
    # La API recibirá el archivo en una ruta temporal; el nombre que importa es el del usuario.
    copy = tmp_path / "upload-1234.tmp.csv"
    copy.write_bytes(ONLINE_RETAIL_CASES.read_bytes())
    saved = save_import(db, access=access_to(make_company()), path=copy,
                        profile=load_builtin_profile("online_retail"), storage=storage,
                        original_filename="ventas_diciembre.csv")
    assert saved.batch.source_filename == "ventas_diciembre.csv"


# --- Lo que no se guarda -----------------------------------------------------

def test_a_file_without_valid_rows_is_rejected_and_nothing_is_saved(access_to, 
        db, make_company, storage, tmp_path):
    bad = tmp_path / "todo_mal.csv"
    bad.write_text("InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n"
                   "536365,85123A,X,6,,2.55,17850,United Kingdom\n", encoding="utf-8")
    company = make_company()

    with pytest.raises(ImportRejected, match="ninguna fila"):
        save_import(db, access=access_to(company), path=bad,
                    profile=load_builtin_profile("online_retail"), storage=storage)
    assert batches_of(db, company) == []
    assert stored_files(storage) == []


def test_files_over_the_size_limit_are_rejected_before_reading(access_to, db, make_company, storage):
    # D16: el límite se comprueba antes de leer el archivo.
    company = make_company()
    with pytest.raises(ImportRejected, match="tamaño"):
        save_import(db, access=access_to(company), path=TPV_CASES,
                    profile=load_builtin_profile("tpv_tienda"), storage=storage,
                    max_bytes=100)
    assert batches_of(db, company) == []


def test_files_over_the_row_limit_are_rejected(access_to, db, make_company, storage):
    company = make_company()
    with pytest.raises(ImportRejected, match="filas"):
        save_import(db, access=access_to(company), path=TPV_CASES,
                    profile=load_builtin_profile("tpv_tienda"), storage=storage,
                    max_rows=10)
    assert batches_of(db, company) == []


def test_a_profile_of_another_company_is_rejected_and_nothing_is_saved(access_to, 
        db, make_company, make_profile, storage):
    # Un fallo real de la base de datos, al crear la carga.
    company_a, company_b = make_company("A"), make_company("B")
    profile_of_b = make_profile(company_b)

    with pytest.raises(IntegrityError):
        save_import(db, access=access_to(company_a), path=ONLINE_RETAIL_CASES,
                    profile=load_builtin_profile("online_retail"), profile_id=profile_of_b.id,
                    storage=storage)
    assert batches_of(db, company_a) == []
    assert stored_files(storage) == []


def test_a_failure_after_storing_the_file_removes_it_and_undoes_the_batch(access_to, 
        db, make_company, storage, monkeypatch):
    # El error se provoca al insertar las líneas, cuando el archivo ya está copiado.
    # El rollback de PostgreSQL y el borrado del archivo son reales.
    import app.services.imports.persistence as persistence

    def failing_insert(*args, **kwargs):
        raise RuntimeError("fallo simulado al insertar las líneas")
    monkeypatch.setattr(persistence, "insert_lines", failing_insert)
    company = make_company()

    with pytest.raises(RuntimeError, match="simulado"):
        save_import(db, access=access_to(company), path=TPV_CASES,
                    profile=load_builtin_profile("tpv_tienda"), storage=storage)
    assert batches_of(db, company) == []
    assert stored_files(storage) == []


# --- Incidencias (tarea 2.4) -------------------------------------------------

def test_every_issue_of_the_import_is_saved_with_the_batch(access_to, db, make_company, storage):
    company = make_company()
    saved = save_import(db, access=access_to(company), path=ONLINE_RETAIL_CASES,
                        profile=load_builtin_profile("online_retail"), storage=storage)
    db.expire_all()

    stored = load_batch_issues(db, access=access_to(company), batch_id=saved.batch.id)
    assert Counter(stored) == Counter(saved.result.issues)


def test_errors_are_kept_although_their_rows_are_not_saved(access_to, db, make_company, storage):
    # D17: las filas con error no son líneas, pero la carga recuerda por qué faltan.
    company = make_company()
    saved = save_import(db, access=access_to(company), path=ONLINE_RETAIL_CASES,
                        profile=load_builtin_profile("online_retail"), storage=storage)

    errors = load_batch_issues(db, access=access_to(company), batch_id=saved.batch.id,
                               level=Level.ERROR)
    assert {(e.row, e.field) for e in errors} == {
        (15, "customer_ref"), (16, "amount"), (17, "transaction_date")}


def test_issues_come_back_ordered_whole_batch_notes_first_then_by_row(access_to, db, make_company, storage):
    company = make_company()
    saved = save_import(db, access=access_to(company), path=TPV_CASES,
                        profile=load_builtin_profile("tpv_tienda"), storage=storage)

    rows = [i.row for i in load_batch_issues(db, access=access_to(company), batch_id=saved.batch.id)]
    without_row = [r for r in rows if r is None]
    assert rows == without_row + sorted(r for r in rows if r is not None)


def test_issues_of_another_company_are_not_returned(access_to, db, make_company, storage):
    company_a, company_b = make_company("A"), make_company("B")
    saved_by_a = save_import(db, access=access_to(company_a), path=ONLINE_RETAIL_CASES,
                             profile=load_builtin_profile("online_retail"), storage=storage)

    assert load_batch_issues(db, access=access_to(company_b), batch_id=saved_by_a.batch.id) == []


# --- Archivo ya importado (tarea 2.5, D4) ------------------------------------

def test_importing_the_same_file_again_is_stopped_with_a_warning(access_to, db, make_company, storage):
    company = make_company()
    profile = load_builtin_profile("tpv_tienda")
    first = save_import(db, access=access_to(company), path=TPV_CASES, profile=profile,
                        storage=storage)

    with pytest.raises(FileAlreadyImported) as stopped:
        save_import(db, access=access_to(company), path=TPV_CASES, profile=profile,
                    storage=storage)

    assert stopped.value.previous_batch_id == first.batch.id
    assert "tpv_tienda_cases.csv" in str(stopped.value)
    assert [b.id for b in batches_of(db, company)] == [first.batch.id]
    assert len(stored_files(storage)) == 1


def test_the_same_content_with_another_name_is_also_detected(access_to, db, make_company, storage, tmp_path):
    # La huella depende del contenido, no del nombre.
    company = make_company()
    profile = load_builtin_profile("tpv_tienda")
    save_import(db, access=access_to(company), path=TPV_CASES, profile=profile, storage=storage)
    renamed = tmp_path / "otro_nombre.csv"
    renamed.write_bytes(TPV_CASES.read_bytes())

    with pytest.raises(FileAlreadyImported):
        save_import(db, access=access_to(company), path=renamed, profile=profile, storage=storage)


def test_a_repeated_file_can_be_imported_when_explicitly_confirmed(access_to, db, make_company, storage):
    company = make_company()
    profile = load_builtin_profile("tpv_tienda")
    save_import(db, access=access_to(company), path=TPV_CASES, profile=profile, storage=storage)

    save_import(db, access=access_to(company), path=TPV_CASES, profile=profile, storage=storage,
                allow_duplicate_file=True)
    assert len(batches_of(db, company)) == 2


def test_the_same_file_in_another_company_is_not_a_repetition(access_to, db, make_company, storage):
    profile = load_builtin_profile("tpv_tienda")
    company_a, company_b = make_company("A"), make_company("B")
    save_import(db, access=access_to(company_a), path=TPV_CASES, profile=profile, storage=storage)

    save_import(db, access=access_to(company_b), path=TPV_CASES, profile=profile, storage=storage)
    assert len(batches_of(db, company_b)) == 1


def test_a_reverted_batch_does_not_count_as_imported(access_to, db, make_company, storage):
    company = make_company()
    profile = load_builtin_profile("tpv_tienda")
    first = save_import(db, access=access_to(company), path=TPV_CASES, profile=profile,
                        storage=storage)
    revert_batch(db, access=access_to(company), batch_id=first.batch.id)

    save_import(db, access=access_to(company), path=TPV_CASES, profile=profile, storage=storage)
    assert len(batches_of(db, company)) == 2


def test_two_imports_of_the_same_file_cannot_check_at_the_same_time(db, engine, make_company):
    # Mientras una importación tiene el bloqueo de (empresa, archivo), otra conexión no
    # puede tomarlo: esperaría a que la primera termine y vería su carga.
    company_a, company_b = make_company("A"), make_company("B")
    sha = hashlib.sha256(TPV_CASES.read_bytes()).hexdigest()
    lock_file_for_import(db, company_a.id, sha)

    with engine.connect() as other:
        try_lock = text("SELECT pg_try_advisory_xact_lock(:key)")
        assert other.scalar(try_lock, {"key": file_lock_key(company_a.id, sha)}) is False
        # El bloqueo es por empresa: otra empresa con el mismo archivo no espera.
        assert other.scalar(try_lock, {"key": file_lock_key(company_b.id, sha)}) is True
        other.rollback()
