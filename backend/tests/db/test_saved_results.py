"""Resultados guardados de los análisis (D68): cuándo valen y cuándo se borran."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select

from app.models import AnalysisResult, BatchStatus, Role
from app.services import saved_results
from app.services.access import AccessDenied, CompanyAccess
from app.services.companies import update_company
from app.services.imports.persistence import revert_batch
from app.services.imports.queue import confirm_batch

pytestmark = pytest.mark.db


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def confirmed(db, make_batch, company):
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    db.flush()
    return batch


class Calculation:
    """Un cálculo que cuenta cuántas veces se hace y devuelve cada vez algo distinto."""

    def __init__(self) -> None:
        self.times = 0

    def __call__(self) -> str:
        self.times += 1
        return f"resultado {self.times}"


def saved(db, company) -> int:
    return db.scalar(select(func.count()).where(AnalysisResult.company_id == company.id))


def test_the_second_time_the_result_is_not_calculated_again(db, owner, confirmed):
    calculate = Calculation()

    first = saved_results.get(db, owner, "productos de marzo", calculate)
    second = saved_results.get(db, owner, "productos de marzo", calculate)

    assert first == second == "resultado 1"
    assert calculate.times == 1


def test_another_request_or_another_company_has_its_own_result(db, owner, confirmed, make_company,
                                                              access_to):
    calculate = Calculation()
    other = access_to(make_company("Otra"))

    results = [saved_results.get(db, owner, "marzo", calculate),
               saved_results.get(db, owner, "abril", calculate),
               saved_results.get(db, other, "marzo", calculate)]

    assert results == ["resultado 1", "resultado 2", "resultado 3"]


def test_confirming_and_reverting_a_batch_forget_the_results(db, owner, company, confirmed,
                                                             make_batch):
    calculate = Calculation()
    saved_results.get(db, owner, "marzo", calculate)
    pending = make_batch(company, content=b"otro")
    pending.status = BatchStatus.PENDING_REVIEW
    db.flush()

    confirm_batch(db, access=owner, batch_id=pending.id)
    assert saved(db, company) == 0
    assert saved_results.get(db, owner, "marzo", calculate) == "resultado 2"

    # Al revertir se borran de verdad: pueden contener identificadores de clientes.
    revert_batch(db, access=owner, batch_id=pending.id)
    assert saved(db, company) == 0
    assert saved_results.get(db, owner, "marzo", calculate) == "resultado 3"


def test_the_time_zone_forgets_the_results_and_the_name_does_not(db, owner, company, confirmed):
    calculate = Calculation()
    saved_results.get(db, owner, "marzo", calculate)

    update_company(db, access=owner, name="Otro nombre")
    assert saved_results.get(db, owner, "marzo", calculate) == "resultado 1"
    update_company(db, access=owner, timezone="Atlantic/Canary")
    assert saved(db, company) == 0
    assert saved_results.get(db, owner, "marzo", calculate) == "resultado 2"


def test_a_result_calculated_while_the_data_changed_is_not_saved(db, owner, company, confirmed):
    def calculate() -> str:
        confirmed.status, confirmed.reverted_at = BatchStatus.REVERTED, datetime.now(timezone.utc)
        db.flush()
        return "a medias"

    assert saved_results.get(db, owner, "marzo", calculate) == "a medias"
    assert saved(db, company) == 0


def test_a_new_version_of_the_code_does_not_use_old_results(db, owner, confirmed, monkeypatch):
    calculate = Calculation()
    saved_results.get(db, owner, "marzo", calculate)

    monkeypatch.setattr(saved_results, "_code_version", lambda: "otra versión")

    assert saved_results.get(db, owner, "marzo", calculate) == "resultado 2"


def test_an_error_is_not_saved(db, owner, company, confirmed):
    def fail() -> str:
        raise ValueError("periodo al revés")

    with pytest.raises(ValueError, match="al revés"):
        saved_results.get(db, owner, "marzo", fail)
    assert saved(db, company) == 0


def test_only_the_latest_results_are_kept(db, owner, company, confirmed, monkeypatch):
    monkeypatch.setattr(saved_results, "MAX_PER_COMPANY", 3)

    for month in range(5):
        saved_results.get(db, owner, f"mes {month}", Calculation())

    assert saved(db, company) == 3


def test_a_saved_result_also_needs_permission(db, owner, company, confirmed, monkeypatch):
    saved_results.get(db, owner, "marzo", Calculation())
    monkeypatch.setattr(CompanyAccess, "permissions", frozenset())

    with pytest.raises(AccessDenied):
        saved_results.get(db, owner, "marzo", Calculation())
    assert owner.role is Role.OWNER


def test_if_it_cannot_be_saved_the_result_is_given_anyway(db, owner, confirmed, monkeypatch, caplog):
    from sqlalchemy.exc import OperationalError

    def broken(*args):
        raise OperationalError("INSERT", {}, Exception("disco lleno"))

    monkeypatch.setattr(saved_results, "_save", broken)

    assert saved_results.get(db, owner, "marzo", Calculation()) == "resultado 1"
    assert "no se pudo guardar" in caplog.text
