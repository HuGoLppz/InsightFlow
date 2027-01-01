"""El informe por correo (mejora 25, D90). Cifras calculadas a mano.

2026-12-01 es martes: el mes completo es noviembre y la semana, del lunes 23 al domingo 29.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.models import (BatchStatus, CompanyMembership, ReportFrequency, ReportSubscription, Role,
                        SalesTarget)
from app.services import report_mail
from app.worker import ReportSender

from tests.api.conftest import FakeMailer

pytestmark = pytest.mark.db

TUESDAY = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)


def _day(month: int, day: int) -> datetime:
    return datetime(2026, month, day, 12, tzinfo=timezone.utc)


@pytest.fixture
def mailer() -> FakeMailer:
    return FakeMailer()


@pytest.fixture
def world(db, make_company, make_user, make_batch, make_line):
    """Una empresa con 100 en octubre, 120 en noviembre antes del 23 y 30 la semana del 23,
    con datos hasta el domingo 29: noviembre son 150; la semana anterior, 20 de los 120."""
    company = make_company("Tienda <Sol>")
    user = make_user("ana@tienda.example")
    db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.READER))
    db.flush()
    batch = make_batch(company)
    batch.status = BatchStatus.CONFIRMED
    batch.confirmed_at = datetime.now(timezone.utc)
    for row, (moment, amount) in enumerate([(_day(10, 1), "100"), (_day(11, 3), "100"),
                                            (_day(11, 18), "20"), (_day(11, 24), "20"),
                                            (_day(11, 29), "10")], start=2):
        make_line(batch, row=row, transaction_date=moment, amount=Decimal(amount), currency="EUR",
                  document_id=f"D-{row}", quantity=Decimal(2))
    db.flush()
    return company, user, batch


def _subscribe(db, company, user, frequency):
    report_mail.subscribe(db, company_id=company.id, user_id=user.id, frequency=frequency)


def _send(db, mailer, now=TUESDAY):
    return report_mail.send_due(db, mailer=mailer, settings=get_settings(), now=now)


def test_the_monthly_report_has_the_figures_and_the_two_links(db, world, mailer):
    company, user, _ = world
    db.add(SalesTarget(company_id=company.id, month=date(2026, 11, 1), currency="EUR", amount=200))
    _subscribe(db, company, user, ReportFrequency.MONTHLY)

    # Los datos acaban el 29: se manda pasados siete días.
    assert _send(db, mailer) == 0
    assert _send(db, mailer, datetime(2026, 12, 8, 10, tzinfo=timezone.utc)) == 1

    mail = mailer.sent[0]
    assert mail.to == "ana@tienda.example"
    assert mail.subject == "Tienda <Sol>: resumen de noviembre de 2026"
    # 150 frente a 100: +50 %. 4 pedidos frente a 1. Objetivo: 150 de 200, el 75 %.
    for text in ("Ventas netas: 150,00 EUR (+50,0 % frente a octubre de 2026)", "Pedidos: 4",
                 "Unidades: 8", "Importe medio: 37,50 EUR", "75,0 % del objetivo de 200,00 EUR"):
        assert text in mail.text
    site = get_settings().app_url.rstrip("/")
    assert f"{site}/empresas/{company.id}/informe?mes=2026-11" in mail.text
    token = db.scalar(select(ReportSubscription.token))
    assert f"{site}/baja-informe#{token}" in mail.text
    assert "150,00 EUR" in mail.html and "Tienda &lt;Sol&gt;" in mail.html and "<Sol>" not in mail.html


def test_the_monthly_report_compares_with_the_year_before_if_there_is_data(db, world, mailer, make_line):
    """Como «Hoy» (D145): noviembre de 2026 frente al de 2025, y el mes anterior, aparte."""
    company, user, batch = world
    for row, (day, amount) in enumerate([(datetime(2025, 11, 1, 12, tzinfo=timezone.utc), "50"),
                                         (datetime(2025, 11, 30, 12, tzinfo=timezone.utc), "150")], start=50):
        make_line(batch, row=row, transaction_date=day, amount=Decimal(amount), currency="EUR", document_id=f"V-{row}")
    _subscribe(db, company, user, ReportFrequency.MONTHLY)

    assert _send(db, mailer, datetime(2026, 12, 8, 10, tzinfo=timezone.utc)) == 1
    text = mailer.sent[0].text
    assert "Ventas netas: 150,00 EUR (-25,0 % frente a noviembre de 2025)" in text
    assert "Frente a octubre de 2026, las ventas netas cambian un +50,0 %" in text


def test_the_weekly_report_is_of_the_last_week_from_monday_to_sunday(db, world, mailer):
    company, user, _ = world
    _subscribe(db, company, user, ReportFrequency.WEEKLY)

    assert _send(db, mailer) == 1
    assert "23/11/2026 al 29/11/2026" in mailer.sent[0].subject
    # 30 frente a los 20 de la semana del 16: +50 %.
    assert "Ventas netas: 30,00 EUR (+50,0 % frente a la semana anterior)" in mailer.sent[0].text


def test_each_period_is_sent_once_also_with_another_worker_or_after_a_restart(db, world, mailer):
    company, user, _ = world
    _subscribe(db, company, user, ReportFrequency.WEEKLY)

    assert _send(db, mailer) == 1
    assert _send(db, mailer) == 0
    assert _send(db, mailer, TUESDAY + timedelta(days=3)) == 0
    assert len(mailer.sent) == 1


def test_a_period_without_data_sends_nothing(db, world, mailer):
    company, user, _ = world
    _subscribe(db, company, user, ReportFrequency.WEEKLY)
    assert _send(db, mailer, datetime(2026, 12, 15, 10, tzinfo=timezone.utc)) == 0      # 7 al 13.
    assert mailer.sent == []


@pytest.mark.parametrize(("now", "sent"), [
    (datetime(2026, 12, 7, 10, tzinfo=timezone.utc), 0),      # Lunes: faltan datos del resto.
    (datetime(2026, 12, 9, 10, tzinfo=timezone.utc), 0),
    (datetime(2026, 12, 10, 6, tzinfo=timezone.utc), 0),      # Jueves antes de las 8 en Madrid.
    (datetime(2026, 12, 10, 8, tzinfo=timezone.utc), 1),      # Jueves: se manda con lo que hay.
])
def test_when_the_data_stop_early_it_waits_three_days(db, world, mailer, make_line, now, sent):
    company, user, batch = world
    make_line(batch, row=7, transaction_date=_day(12, 1), amount=Decimal("5"), currency="EUR",
              document_id="D-7", quantity=Decimal(1))       # La semana del 30/11 al 6/12.
    _subscribe(db, company, user, ReportFrequency.WEEKLY)

    assert _send(db, mailer, now) == sent
    if sent:
        assert "Datos hasta el 01/12/2026: el periodo está incompleto." in mailer.sent[0].text


def test_who_leaves_the_company_stops_receiving_it(db, world, mailer):
    company, user, _ = world
    _subscribe(db, company, user, ReportFrequency.WEEKLY)
    db.execute(delete(CompanyMembership).where(CompanyMembership.user_id == user.id))

    assert _send(db, mailer) == 0
    assert db.scalar(select(ReportSubscription)) is None


def test_a_closed_company_and_the_shared_account_get_nothing(db, world, mailer, monkeypatch):
    company, user, _ = world
    _subscribe(db, company, user, ReportFrequency.WEEKLY)
    monkeypatch.setattr(get_settings(), "shared_account_email", user.email)
    assert _send(db, mailer) == 0

    monkeypatch.setattr(get_settings(), "shared_account_email", None)
    company.delete_after = TUESDAY
    db.flush()
    assert _send(db, mailer) == 0


def test_a_mail_that_fails_is_tried_again(db, world, mailer):
    company, user, _ = world
    _subscribe(db, company, user, ReportFrequency.WEEKLY)
    mailer.fail = True
    assert _send(db, mailer) == 0

    mailer.fail = False
    assert _send(db, mailer) == 1


def test_the_worker_looks_every_ten_minutes(db, world, mailer):
    company, user, _ = world
    _subscribe(db, company, user, ReportFrequency.WEEKLY)
    sender = ReportSender(mailer, get_settings())

    assert sender.run_if_due(db, now=TUESDAY) == 1
    assert sender.run_if_due(db, now=TUESDAY + timedelta(minutes=9)) is None
    assert sender.run_if_due(db, now=TUESDAY + timedelta(minutes=10)) == 0


def test_the_report_goes_in_the_language_of_who_receives_it(db, world, mailer):
    company, user, _ = world
    db.add(SalesTarget(company_id=company.id, month=date(2026, 11, 1), currency="EUR", amount=200))
    after = datetime(2026, 12, 8, 10, tzinfo=timezone.utc)
    for language, frequency in (("en", ReportFrequency.MONTHLY), ("fr", ReportFrequency.MONTHLY)):
        user.language = language
        db.execute(delete(ReportSubscription))
        _subscribe(db, company, user, frequency)
        assert _send(db, mailer, after) == 1

    english, french = mailer.sent
    assert english.subject == "Tienda <Sol>: summary of November 2026"
    assert "Net sales: EUR 150.00 (+50.0% against October 2026)" in english.text
    assert "Target: 75.0% of the target of EUR 200.00" in english.text
    assert '<html lang="en">' in english.html
    assert french.subject == "Tienda <Sol>\u00a0: résumé de novembre 2026"
    assert "Ventes nettes\u00a0: 150,00 EUR (+50,0 % par rapport à octobre 2026)" in french.text
    assert '<html lang="fr">' in french.html
