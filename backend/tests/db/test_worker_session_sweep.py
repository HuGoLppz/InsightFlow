"""El trabajador limpia las sesiones caducadas cuando no tiene importaciones (entrada 49)."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.models import UserSession
from app.services import auth
from app.worker import SessionSweeper

pytestmark = pytest.mark.db

T0 = datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def stale_session(db):
    auth.create_user(db, email="ana@tienda.example", display_name="Ana", password="secreta-de-ana")
    auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0 - timedelta(days=8))


def sessions(db) -> int:
    return db.scalar(select(func.count()).select_from(UserSession))


def test_the_first_idle_moment_purges_and_then_waits_an_hour(db, stale_session):
    sweeper = SessionSweeper(every=timedelta(hours=1))

    assert sweeper.run_if_due(db, now=T0) == 1
    assert sessions(db) == 0

    auth.login(db, email="ana@tienda.example", password="secreta-de-ana", now=T0 - timedelta(days=8))
    assert sweeper.run_if_due(db, now=T0 + timedelta(minutes=59)) is None
    assert sessions(db) == 1
    assert sweeper.run_if_due(db, now=T0 + timedelta(hours=1)) == 1
    assert sessions(db) == 0
