"""Los avisos por correo (D144)."""

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import Alert, AlertSubscription, CompanyMembership, Role
from app.services import alert_mail
from app.services.mail import MailError

from tests.api.conftest import FakeMailer

pytestmark = pytest.mark.db

NOW = datetime(2027, 1, 5, 10, tzinfo=timezone.utc)


@pytest.fixture
def world(db, make_company, make_user):
    company, user = make_company("Tienda <Sol>"), make_user("ana@tienda.example")
    db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.READER))
    db.flush()

    def alert(kind="sales_drop", created=NOW, **more):
        data = {"value": "800.00", "reference": "1000.00", "change_pct": "-20.0"} if kind == "sales_drop" else {}
        row = Alert(company_id=company.id, kind=kind, currency="EUR" if data else "", period=date(2026, 12, 1),
                    data=data, created_at=created, **more)
        db.add(row)
        db.flush()
        return row

    alert(kind="returns_up", created=NOW - timedelta(days=9)).data = {"value": "1", "reference": "1"}
    alert_mail.subscribe(db, company_id=company.id, user_id=user.id, wanted=True)
    sub = db.scalar(select(AlertSubscription))
    sub.sent_through = NOW - timedelta(days=1)
    db.flush()
    return company, user, alert


def _send(db, mailer, now=NOW):
    return alert_mail.send_due(db, mailer=mailer, settings=get_settings(), now=now)


def test_the_new_ones_go_together_and_once(db, world):
    company, _user, alert = world
    mailer = FakeMailer()
    assert _send(db, mailer) == 0           # El de antes de apuntarse no sale.
    alert()
    alert("no_data")

    assert _send(db, mailer) == 1
    assert _send(db, mailer) == 0
    [mail] = mailer.sent
    assert mail.to == "ana@tienda.example" and mail.subject == "Tienda <Sol>: 2 avisos nuevos"
    assert "En diciembre de 2026 vendiste 800,00 EUR, un 20,0 % menos que el mes anterior (1.000,00 EUR)." in mail.text
    assert "Han pasado 35 días" in mail.text
    token = db.scalar(select(AlertSubscription.token))
    assert f"/baja-informe#{token}" in mail.text and f"/empresas/{company.id}/avisos" in mail.text
    assert "<Sol>" not in mail.html


def test_it_is_tried_again_if_the_server_fails(db, world):
    class Broken:
        def send(self, mail):
            raise MailError("caído")
    world[2]()
    assert _send(db, Broken()) == 0
    assert _send(db, FakeMailer()) == 1


def test_not_at_night_nor_what_is_already_over(db, world):
    alert = world[2]
    alert(retired_at=NOW)
    assert _send(db, FakeMailer()) == 0
    alert("no_data")
    assert _send(db, FakeMailer(), NOW.replace(hour=3)) == 0
