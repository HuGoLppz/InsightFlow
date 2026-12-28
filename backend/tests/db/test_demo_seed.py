"""La empresa de la demostración, creada entera por los servicios de la aplicación."""

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.models import (BatchStatus, ChartNote, Company, CompanyMembership, ImportBatch, MergedCode, Role,
                        SalesLine, SalesTarget, SavedView, StockSnapshot, TargetScope, User)
from app.services import auth, demo_data, demo_seed

END = date(2026, 6, 14)
PASSWORD = "una-clave-solo-de-tests"


@pytest.fixture
def small(tmp_path):
    """Solo los dos últimos meses de ventas: basta para comprobar que se guarda todo."""
    demo = demo_data.build(END)
    since = END - timedelta(days=60)
    demo.tpv = [row for row in demo.tpv if row[0] >= since]
    demo.wholesale = [row for row in demo.wholesale if row[0] >= since]
    # Un pedido entero: sus datos solo están en la primera fila.
    first = next(i for i, (day, row) in enumerate(demo.online) if day >= since and row[1])
    demo.online = demo.online[first:]
    # Una fila con la tarjeta en minúsculas, para que haya algo que unir.
    card = list(demo_data._TPV_COLUMNS).index("customer_ref")
    demo.tpv[0][1][card], demo.tpv[1][1][card] = "T-0042", "t-0042"
    return demo, demo_data.write(demo, tmp_path / "archivos")


def count(db, model, company_id):
    return db.scalar(select(func.count()).select_from(model).where(model.company_id == company_id))


def test_it_creates_everything_once(db, make_user, tmp_path, small):
    demo, files = small
    user = make_user()
    options = dict(user_id=user.id, password=PASSWORD, demo=demo, files=files, storage=tmp_path / "storage")
    seeded = demo_seed.seed(db, **options)
    company_id = seeded.company_id

    assert [errors for _, _, errors in seeded.imported] == [0, 0, 0]
    batches = db.scalars(select(ImportBatch).where(ImportBatch.company_id == company_id)).all()
    assert [batch.status for batch in batches] == [BatchStatus.CONFIRMED] * 3
    last = db.scalar(select(func.max(SalesLine.transaction_date)).where(SalesLine.company_id == company_id))
    assert last.date() <= demo.history_end           # Lo de esta semana, sin importar.
    roles = dict(db.execute(select(User.email, CompanyMembership.role).join(
        CompanyMembership, CompanyMembership.user_id == User.id).where(
        CompanyMembership.company_id == company_id)).all())
    assert roles == {user.email: Role.OWNER} | {email: role for email, _, role in demo_seed.TEAM}
    assert count(db, StockSnapshot, company_id) == 1
    assert count(db, ChartNote, company_id) == 3
    assert count(db, SavedView, company_id) == len(demo_seed._VIEWS)
    assert count(db, MergedCode, company_id) == 1
    scopes = set(db.scalars(select(SalesTarget.scope).where(SalesTarget.company_id == company_id)))
    assert scopes == set(TargetScope)

    with pytest.raises(demo_seed.AlreadyThere):
        demo_seed.seed(db, **options)


def test_nothing_is_left_when_it_fails(db, make_user, tmp_path, small, monkeypatch):
    demo, files = small

    def broken(*args, **kwargs):
        raise RuntimeError("sin espacio en el disco")

    monkeypatch.setattr(demo_seed.stock, "save", broken)
    with pytest.raises(RuntimeError, match="sin espacio"):
        demo_seed.seed(db, user_id=make_user().id, password=PASSWORD, demo=demo, files=files,
                       storage=tmp_path / "storage")
    assert db.scalar(select(Company.id).where(Company.name == demo_seed.COMPANY_NAME)) is None


def test_someone_who_already_exists_keeps_their_password(db, make_company):
    email = demo_seed.TEAM[0][0]
    before = auth.create_user(db, email=email, display_name="Otra persona", password="la-que-ya-tenia-antes")
    old = before.password_hash
    demo_seed._add_team(db, make_company().id, PASSWORD)
    assert db.scalar(select(User.password_hash).where(User.email == email)) == old
