"""Aislamiento entre empresas en todas las operaciones del servicio (tarea 2.7).

InsightFlow.md §5: «Las pruebas deberán comprobar que una empresa no puede
consultar ni modificar datos de otra». Cada test usa dos empresas con datos
reales y comprueba, después de cada operación, que la otra empresa sigue intacta.
"""

from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import BatchStatus, Company, ImportBatch, Role, SalesLine
from app.services.access import AccessDenied
from app.services.imports.persistence import (BatchNotFound, load_batch_issues, revert_batch,
                                              save_import)
from app.services.imports.profiles import load_builtin_profile

pytestmark = pytest.mark.db

TPV_CASES = Path(__file__).resolve().parents[2] / "sample-data" / "examples" / "tpv_tienda_cases.csv"


@pytest.fixture
def storage(tmp_path) -> Path:
    return tmp_path / "storage"


@pytest.fixture
def two_companies(db, make_company, access_to, storage):
    """Empresas A y B, cada una con una carga del mismo archivo."""
    company_a, company_b = make_company("A"), make_company("B")
    access_a, access_b = access_to(company_a), access_to(company_b)
    profile = load_builtin_profile("tpv_tienda")
    batch_a = save_import(db, access=access_a, path=TPV_CASES, profile=profile,
                          storage_dir=storage).batch
    batch_b = save_import(db, access=access_b, path=TPV_CASES, profile=profile,
                          storage_dir=storage).batch
    return access_a, batch_a, access_b, batch_b


def company_of(db, batch) -> Company:
    return db.get(Company, batch.company_id)


def assert_intact(db, storage, batch) -> None:
    db.expire_all()
    stored = db.get(ImportBatch, batch.id)
    assert stored.status is BatchStatus.CONFIRMED
    assert db.scalar(select(func.count()).where(SalesLine.import_batch_id == batch.id)) == 9
    assert (storage / str(batch.company_id) / str(batch.id) / "original.csv").exists()


def test_a_company_cannot_read_the_issues_of_another(db, two_companies):
    access_a, _, _, batch_b = two_companies
    assert load_batch_issues(db, access=access_a, batch_id=batch_b.id) == []


def test_a_company_cannot_revert_a_batch_of_another(db, two_companies, storage):
    access_a, _, _, batch_b = two_companies
    with pytest.raises(BatchNotFound):
        revert_batch(db, access=access_a, batch_id=batch_b.id, storage_dir=storage)
    assert_intact(db, storage, batch_b)


def test_reverting_its_own_batch_does_not_touch_the_other_company(db, two_companies, storage):
    access_a, batch_a, _, batch_b = two_companies
    revert_batch(db, access=access_a, batch_id=batch_a.id, storage_dir=storage)
    assert_intact(db, storage, batch_b)


def test_a_company_cannot_import_with_a_profile_of_another(db, two_companies, make_profile,
                                                           storage):
    access_a, _, access_b, batch_b = two_companies
    profile_of_b = make_profile(company_of(db, batch_b))
    with pytest.raises(IntegrityError):
        save_import(db, access=access_a, path=TPV_CASES, profile=load_builtin_profile("tpv_tienda"),
                    profile_id=profile_of_b.id, storage_dir=storage, allow_duplicate_file=True)
    assert_intact(db, storage, batch_b)


def test_a_user_of_one_company_gets_no_access_to_the_other(db, two_companies):
    from app.services.access import require_access
    access_a, _, access_b, _ = two_companies
    with pytest.raises(AccessDenied):
        require_access(db, user_id=access_a.user_id, company_id=access_b.company_id)


# --- Permisos por rol dentro de la propia empresa (D19) ----------------------

@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_roles_without_import_permission_cannot_import(db, make_company, access_to, storage, role):
    company = make_company()
    with pytest.raises(AccessDenied, match="importar"):
        save_import(db, access=access_to(company, role), path=TPV_CASES,
                    profile=load_builtin_profile("tpv_tienda"), storage_dir=storage)
    assert db.scalar(select(func.count()).select_from(ImportBatch)) == 0


@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_roles_without_import_permission_cannot_revert(db, two_companies, access_to, storage, role):
    access_a, batch_a, _, _ = two_companies
    company_a = company_of(db, batch_a)
    with pytest.raises(AccessDenied, match="importar"):
        revert_batch(db, access=access_to(company_a, role), batch_id=batch_a.id,
                     storage_dir=storage)
    assert_intact(db, storage, batch_a)


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_read_the_issues_of_its_company(db, two_companies, access_to, role):
    _, batch_a, _, _ = two_companies
    company_a = company_of(db, batch_a)
    issues = load_batch_issues(db, access=access_to(company_a, role), batch_id=batch_a.id)
    assert issues


def test_the_batch_records_who_imported_it(db, two_companies):
    access_a, batch_a, _, _ = two_companies
    assert db.get(ImportBatch, batch_a.id).created_by == access_a.user_id
