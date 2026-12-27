"""Comparación con otras tiendas (D115). Los cuartiles esperados, a mano."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError

from app.models import (ActivityLog, BatchStatus, BenchmarkResult, CompanyMembership, Role)
from app.services import benchmark
from app.services.dev_seed import DEMO_COMPANY_NAME
from app.services.imports.canonical import LineType
from app.worker import BenchmarkRunner

pytestmark = pytest.mark.db

APRIL_8 = datetime(2026, 4, 8, 9, tzinfo=timezone.utc)
MAY_8 = datetime(2026, 5, 8, 9, tzinfo=timezone.utc)


def at(year, month, day):
    return datetime(year, month, day, 12, tzinfo=timezone.utc)


@pytest.fixture
def shop(db, make_company, make_user, join, make_batch, make_line):
    """Una tienda con importe medio `100 + 10·i` en marzo de 2026, que un año antes vendió
    200: crece un 10·i %. También vende en abril, para el cálculo siguiente."""
    made = []

    def make(i, *, sector="moda", owner=None, name=None, example=False, currency="EUR"):
        number = len(made)
        company = make_company(name or f"Tienda {number}")
        company.benchmark_sector, company.is_example = sector, example
        owner = owner or make_user(f"dueña{number}@example.com")
        join(owner, company, Role.OWNER)
        batch = make_batch(company, content=f"tienda {number}".encode())
        amount = Decimal(100 + 10 * i)
        lines = [(at(2025, 3, 1), Decimal(200)), (at(2026, 3, 1), amount),
                 (at(2026, 3, 31), amount), (at(2026, 4, 1), amount), (at(2026, 4, 30), amount)]
        for row, (moment, value) in enumerate(lines, start=2):
            make_line(batch, row, transaction_date=moment, amount=value, currency=currency,
                      document_id=f"{number}-{row}")
        batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
        made.append(company)
        db.commit()
        return company
    return make


def results(db, metric="average_order_value"):
    db.expire_all()
    return {(r.month.month, r.sector, r.currency): (r.p25, r.median, r.p75)
            for r in db.scalars(select(BenchmarkResult).where(BenchmarkResult.metric == metric))}


def test_quartiles_of_ten_companies(db, shop):
    for i in range(10):
        shop(i)

    BenchmarkRunner().run_if_due(db, now=APRIL_8)

    # 100, 110… 190: p25 = 122,5 → 123; mediana 145; p75 = 167,5 → 168.
    assert results(db) == {(3, "moda", "EUR"): (123, 145, 168)}
    assert results(db, "growth_pct") == {(3, "moda", "EUR"): (23, 45, 68)}
    assert results(db, "return_rate_pct") == {}     # Con menos de 10 ventas no hay tasa.


@pytest.mark.parametrize("tenth", [
    None,
    {"example": True},
    {"name": DEMO_COMPANY_NAME},
    {"sector": "hogar"},
    {"currency": "GBP"},
    {"sector": None},
], ids=["solo nueve", "ejemplo", "demostración", "otro sector", "otra moneda", "no participa"])
def test_nothing_is_kept_without_ten_companies(db, shop, tenth):
    for i in range(9):
        shop(i)
    if tenth:
        shop(9, **tenth)

    benchmark.run_due(db, now=APRIL_8)

    assert results(db) == {}


def test_one_company_per_owner(db, shop, make_user):
    owner = make_user("cadena@example.com")
    for i in range(10):
        shop(i, owner=owner if i < 2 else None)

    benchmark.run_due(db, now=APRIL_8)

    assert results(db) == {}


def test_the_shared_demo_account_does_not_count(db, shop, make_user, join, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "shared_account_email", "demo@example.com")
    companies = [shop(i) for i in range(10)]
    join(make_user("demo@example.com"), companies[0], Role.READER)
    db.commit()

    benchmark.run_due(db, now=APRIL_8)

    assert results(db) == {}


def test_once_a_month_and_leaving_shows_in_the_next_one(db, shop):
    companies = [shop(i) for i in range(10)]
    benchmark.run_due(db, now=APRIL_8 - timedelta(days=1))
    assert results(db) == {}                        # Antes del día 8 no se calcula.
    benchmark.run_due(db, now=APRIL_8)

    companies[0].benchmark_sector = None
    db.commit()
    benchmark.run_due(db, now=APRIL_8 + timedelta(days=5))
    assert results(db) == {(3, "moda", "EUR"): (123, 145, 168)}
    benchmark.run_due(db, now=MAY_8)

    assert list(results(db)) == [(3, "moda", "EUR")]    # En abril ya son 9.


@pytest.fixture
def mine(db, shop, dev_user, client):
    company = shop(9, owner=dev_user)
    for i in range(9):
        shop(i)
    return company


def url(company):
    return f"/companies/{company.id}/benchmark"


def test_own_value_and_its_quarter(db, client, mine):
    benchmark.run_due(db, now=APRIL_8)

    body = client.get(url(mine)).json()

    assert (body["sector"], body["month"]) == ("moda", "2026-03-01")
    [euros] = body["by_currency"]
    found = {m["metric"]: m for m in euros["metrics"]}
    average = found["average_order_value"]
    assert (average["own"], average["p25"], average["median"], average["p75"], average["quarter"]) \
        == ("190.00", "123", "145", "168", 4)
    returns = found["return_rate_pct"]
    assert (returns["own"], returns["median"], returns["quarter"]) == (None, None, None)
    assert "companies" not in str(body) and "count" not in str(body)


def test_who_does_not_take_part_sees_no_figures(db, client, mine):
    benchmark.run_due(db, now=APRIL_8)
    assert client.put(url(mine), json={"sector": None}).status_code == 200

    body = client.get(url(mine)).json()

    assert (body["sector"], body["by_currency"]) == (None, [])
    assert [s["id"] for s in body["sectors"]][:2] == ["alimentacion", "moda"]


def test_only_the_owner_joins_and_it_is_logged(db, client, mine, dev_user):
    client.put(url(mine), json={"sector": None})
    assert client.put(url(mine), json={"sector": "hogar"}).json()["sector"] == "hogar"
    assert client.put(url(mine), json={"sector": "inventado"}).status_code == 422
    membership = db.scalar(select(CompanyMembership).where(
        CompanyMembership.company_id == mine.id, CompanyMembership.user_id == dev_user.id))
    membership.role = Role.ADMIN
    db.commit()
    assert client.put(url(mine), json={"sector": None}).status_code == 403

    actions = db.execute(select(ActivityLog.action, ActivityLog.detail)
                         .where(ActivityLog.company_id == mine.id)
                         .order_by(ActivityLog.created_at, ActivityLog.id)).all()
    assert [tuple(a) for a in actions] == [("company.benchmark_left", ""),
                                           ("company.benchmark_joined", "Hogar y decoración")]


def test_repeat_and_return_rates(db, make_company, make_user, join, make_batch, make_line):
    company = make_company()
    user = make_user("una@example.com")
    join(user, company, Role.OWNER)
    batch = make_batch(company)
    rows = iter(range(2, 1000))

    def sale(moment, ref, kind=LineType.SALE, amount=10):
        make_line(batch, next(rows), transaction_date=moment, amount=Decimal(amount),
                  currency="EUR", customer_ref=ref, line_type=kind, document_id=f"{ref}-{moment}")

    sale(at(2025, 1, 1), "antiguo")                   # Historia de sobra antes del grupo.
    # El grupo de marzo de 2026: primera compra entre el 03/10/2025 y el 31/12/2025.
    for n in range(10):
        sale(at(2025, 11, 10), f"c{n}")
    for n in range(4):
        sale(at(2025, 12, 1), f"c{n}")                # 4 de 10 vuelven en 90 días.
    for n in range(10):
        sale(at(2026, 3, 1), "antiguo")
    sale(at(2026, 3, 31), "antiguo", LineType.RETURN, -11)     # 11 de 100 vendidos.
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    db.commit()

    from app.services.access import require_access
    access = require_access(db, user_id=user.id, company_id=company.id)
    found = benchmark.company_metrics(db, access, at(2026, 3, 1).date())["EUR"]

    assert found["repeat_90d_pct"] == 40
    assert found["return_rate_pct"] == 11


def test_the_application_cannot_write_the_results(db):
    db.execute(text("SET LOCAL ROLE insightflow_app"))
    with pytest.raises(ProgrammingError):
        db.execute(text("INSERT INTO benchmark_runs (month) VALUES ('2026-01-01')"))
    db.rollback()


def test_the_results_name_no_company():
    assert not [c for c in BenchmarkResult.__table__.columns.keys() if "company" in c]
