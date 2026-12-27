"""Borrar una empresa, con 7 días de margen (D61), y borrar la propia cuenta (D62)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import (Company, CompanyMembership, ImportBatch, ImportIssue, ImportProfile,
                        Invitation, Role, SalesBucket, ImportedLine, User)
from app.services import accounts, auth, companies, company_deletion, invitations
from app.services.access import AccessDenied, require_access
from app.services.errors import Conflict, NotFound
from app.services.imports.persistence import save_import
from app.services.imports.profiles import load_builtin_profile
from app.worker import work_once

pytestmark = pytest.mark.db

T0 = datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)
AFTER = T0 + timedelta(days=7)
PASSWORD = "secreta-de-olga"
TPV_CASES = Path(__file__).resolve().parents[2] / "sample-data" / "examples" / "tpv_tienda_cases.csv"


@pytest.fixture
def storage(tmp_path) -> Path:
    return tmp_path / "storage"


@pytest.fixture
def olga(db):
    return auth.create_user(db, email="olga@example.com", display_name="Olga", password=PASSWORD)


@pytest.fixture
def shop(db, olga):
    created = companies.create_company(db, user_id=olga.id, name="Tienda Centro")
    return db.get(Company, created.id)


def access(db, user, company):
    return require_access(db, user_id=user.id, company_id=company.id)


def close(db, user, company, *, password=PASSWORD, name="Tienda Centro", now=T0):
    return company_deletion.request_deletion(db, access=access(db, user, company), user=user,
                                             password=password, name=name, now=now)


def import_example(db, user, company, storage):
    profile = load_builtin_profile("tpv_tienda")
    row = ImportProfile(company_id=company.id, name=profile.name,
                        definition=profile.model_dump(mode="json"))
    db.add(row)
    db.flush()
    return save_import(db, access=access(db, user, company), path=TPV_CASES, profile=profile,
                       profile_id=row.id, storage=storage).batch


def rows_of(db, company_id) -> int:
    return sum(db.scalar(select(func.count()).select_from(model).where(model.company_id == company_id))
               for model in (CompanyMembership, ImportBatch, ImportIssue, ImportProfile, Invitation,
                             SalesBucket, ImportedLine))


def purge(db, storage, now) -> None:
    while company_deletion.purge_next_company(db, storage=storage, now=now, chunk_rows=4):
        pass


# --- La empresa --------------------------------------------------------------------------

def test_deleting_closes_the_access_at_once_and_keeps_the_data(db, olga, shop, storage):
    import_example(db, olga, shop, storage)
    before = rows_of(db, shop.id)

    pending = close(db, olga, shop)

    assert (pending.name, pending.delete_after) == ("Tienda Centro", AFTER)
    with pytest.raises(AccessDenied):
        access(db, olga, shop)
    assert companies.list_user_companies(db, user_id=olga.id) == []
    assert company_deletion.list_pending(db, user_id=olga.id, now=T0) == [pending]
    purge(db, storage, now=AFTER - timedelta(seconds=1))
    assert rows_of(db, shop.id) == before


def test_cancelling_gives_everything_back(db, olga, shop):
    close(db, olga, shop)

    company_deletion.cancel_deletion(db, user_id=olga.id, company_id=shop.id,
                                     now=AFTER - timedelta(seconds=1))

    assert access(db, olga, shop).role is Role.OWNER
    assert company_deletion.list_pending(db, user_id=olga.id, now=T0) == []


def test_after_the_margin_it_cannot_be_cancelled(db, olga, shop):
    close(db, olga, shop)

    with pytest.raises(NotFound):
        company_deletion.cancel_deletion(db, user_id=olga.id, company_id=shop.id, now=AFTER)
    assert company_deletion.list_pending(db, user_id=olga.id, now=AFTER) == []


@pytest.mark.parametrize("wrong, error", [
    ({"password": "no-es-la-suya"}, auth.WrongPassword),
    ({"name": "Tienda centro"}, company_deletion.WrongName),
])
def test_it_needs_the_password_and_the_exact_name(db, olga, shop, wrong, error):
    with pytest.raises(error):
        close(db, olga, shop, **wrong)

    assert access(db, olga, shop)


@pytest.mark.parametrize("role", [Role.ADMIN, Role.ANALYST, Role.READER])
def test_only_an_owner_deletes_sees_or_cancels(db, olga, shop, make_user, role):
    other = make_user("otra@example.com")
    auth.set_password(db, other, PASSWORD)
    auth.grant(db, other, shop, role)

    with pytest.raises(AccessDenied):
        close(db, other, shop)

    close(db, olga, shop)
    assert company_deletion.list_pending(db, user_id=other.id, now=T0) == []
    with pytest.raises(NotFound):
        company_deletion.cancel_deletion(db, user_id=other.id, company_id=shop.id, now=T0)


def test_an_invitation_to_a_closing_company_stops_working(db, olga, shop):
    token = invitations.create_invitation(db, access=access(db, olga, shop), email="ana@example.com",
                                          role=Role.READER, now=T0).token
    close(db, olga, shop)

    with pytest.raises(invitations.InvitationNotFound):
        invitations.describe(db, token, now=T0)


def test_after_the_margin_everything_is_deleted_and_nothing_of_others(db, olga, shop, storage):
    other = db.get(Company, companies.create_company(db, user_id=olga.id, name="Otra").id)
    import_example(db, olga, shop, storage)
    import_example(db, olga, other, storage)
    others_before = rows_of(db, other.id)
    company_id = shop.id
    close(db, olga, shop)

    purge(db, storage, now=AFTER)

    db.expire_all()
    assert db.get(Company, company_id) is None
    assert rows_of(db, company_id) == 0
    assert not (storage / str(company_id)).exists()
    assert rows_of(db, other.id) == others_before
    assert list((storage / str(other.id)).rglob("original*"))
    assert db.get(User, olga.id) is not None       # La cuenta no se toca.


def test_the_worker_does_it_when_there_are_no_imports(db, olga, shop, storage):
    close(db, olga, shop, now=datetime.now(timezone.utc) - timedelta(days=8))
    company_id = shop.id

    while work_once(db, storage=storage) is not None:
        pass

    db.expire_all()
    assert db.get(Company, company_id) is None


def test_if_the_files_cannot_be_deleted_the_company_stays_to_retry(db, olga, shop, storage):
    class Broken:
        def delete_prefix(self, prefix):
            raise OSError("disco lleno")

        def where(self, prefix):
            return prefix

    close(db, olga, shop)

    assert company_deletion.purge_next_company(db, storage=Broken(), now=AFTER) is None
    db.expire_all()
    assert db.get(Company, shop.id) is not None

    purge(db, storage, now=AFTER + company_deletion.RETRY_AFTER)
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Company)) == 0


def test_a_company_whose_files_cannot_be_deleted_does_not_hold_the_others(db, olga, shop, tmp_path):
    second = db.get(Company, companies.create_company(db, user_id=olga.id, name="Tienda Sur").id)
    first_id, second_id = shop.id, second.id

    class BrokenForTheFirst:
        def delete_prefix(self, prefix):
            if prefix.startswith(str(first_id)):
                raise OSError("permiso denegado")

        def where(self, prefix):
            return prefix

    close(db, olga, shop)
    close(db, olga, second, name="Tienda Sur", now=T0 + timedelta(minutes=1))
    now = AFTER + timedelta(minutes=2)

    for _ in range(3):
        company_deletion.purge_next_company(db, storage=BrokenForTheFirst(), now=now)

    db.expire_all()
    assert db.get(Company, first_id) is not None
    assert db.get(Company, second_id) is None


# --- La cuenta ---------------------------------------------------------------------------

def test_deleting_an_account_removes_it_and_keeps_its_imports_without_author(db, olga, shop, storage,
                                                                             make_user):
    auth.grant(db, make_user("otra@example.com"), shop, Role.OWNER)
    batch = import_example(db, olga, shop, storage)
    token = auth.login(db, email=olga.email, password=PASSWORD).token
    user_id = olga.id

    accounts.delete_account(db, olga, password=PASSWORD)

    db.expire_all()
    assert db.get(User, user_id) is None
    assert auth.resolve(db, token) is None
    assert db.get(ImportBatch, batch.id).created_by is None
    assert db.get(CompanyMembership, (shop.id, user_id)) is None


def test_the_last_owner_of_a_company_cannot_delete_the_account(db, olga, shop):
    with pytest.raises(Conflict, match="Tienda Centro"):
        accounts.delete_account(db, olga, password=PASSWORD)

    assert db.get(User, olga.id) is olga


def test_a_company_already_being_deleted_does_not_hold_the_account(db, olga, shop):
    close(db, olga, shop)
    user_id = olga.id

    accounts.delete_account(db, olga, password=PASSWORD)

    db.expire_all()
    assert db.get(User, user_id) is None


def test_deleting_the_account_needs_the_password(db, olga):
    with pytest.raises(auth.WrongPassword):
        accounts.delete_account(db, olga, password="no-es-la-suya")

    assert db.get(User, olga.id) is olga
