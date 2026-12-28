"""Descargas programadas (D113). Mismo mundo que el informe por correo.

2026-12-01 es martes: el mes completo es noviembre y la semana, del lunes 23 al domingo 29.
"""

import io
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from openpyxl import load_workbook
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.models import (BatchStatus, CompanyMembership, ReportDownload, ReportFrequency, Role,
                        ViewScreen)
from app.services import saved_views, scheduled_downloads
from app.services.access import AccessDenied, require_access
from app.services.errors import Conflict, NotFound
from app.worker import ReportSender

from tests.api.conftest import FakeMailer

pytestmark = pytest.mark.db

TUESDAY = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
LATE = datetime(2026, 12, 8, 10, tzinfo=timezone.utc)
PARAMS = {"agrupar": "month", "columnas": "net_sales", "periodo": "last12m"}


@pytest.fixture
def mailer() -> FakeMailer:
    return FakeMailer()


@pytest.fixture
def world(db, make_company, make_user, make_batch, make_line):
    company = make_company("Tienda Sol")
    owner, ana = make_user("jefa@tienda.example"), make_user("ana@tienda.example")
    for user, role in ((owner, Role.OWNER), (ana, Role.ANALYST)):
        db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=role))
    db.flush()
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, (month, day, amount) in enumerate(
            [(10, 1, "100"), (11, 3, "100"), (11, 18, "20"), (11, 24, "20"), (11, 29, "10")], start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, month, day, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), currency="EUR", document_id=f"D-{row}", quantity=Decimal(1))
    db.flush()
    return company, owner, ana


def access(db, company, user):
    return require_access(db, user_id=user.id, company_id=company.id)


def report(db, company, user, *, shared=False, name="Ventas por mes", params=PARAMS):
    return saved_views.create(db, access=access(db, company, user), name=name,
                              screen=ViewScreen.REPORT, params=params, shared=shared)


def schedule(db, company, user, view, frequency=ReportFrequency.MONTHLY):
    scheduled_downloads.save(db, access=access(db, company, user), view_id=view.id,
                             frequency=frequency)


def send(db, mailer, now=LATE):
    return scheduled_downloads.send_due(db, mailer=mailer, settings=get_settings(), now=now)


def sheet(mail):
    attachment, = mail.attachments
    assert attachment.filename.endswith(".xlsx")
    return [row for row in load_workbook(io.BytesIO(attachment.content), read_only=True)["Datos"]
            .iter_rows(values_only=True)]


def test_the_excel_covers_the_report_period_up_to_the_complete_month(db, world, mailer):
    company, owner, ana = world
    schedule(db, company, ana, report(db, company, ana))

    assert send(db, mailer, TUESDAY) == 0           # Faltan datos del final: se espera.
    assert send(db, mailer) == 1

    mail = mailer.sent[0]
    assert mail.to == "ana@tienda.example"          # Solo a la propia persona.
    assert mail.subject == "Tienda Sol: Ventas por mes, noviembre de 2026"
    assert "Datos hasta el 29/11/2026" in mail.text and "/baja-informe#" in mail.text
    rows = sheet(mail)
    assert [(r[0], r[1]) for r in rows[1:]] == [
        ("octubre de 2026", 100), ("noviembre de 2026", 150), ("Total", 250)]
    assert send(db, mailer, LATE + timedelta(hours=1)) == 0        # Una sola vez.


def test_weekly_and_before_eight_nothing(db, world, mailer):
    company, _, ana = world
    schedule(db, company, ana, report(db, company, ana), ReportFrequency.WEEKLY)

    assert send(db, mailer, TUESDAY.replace(hour=6)) == 0       # Las 7 en Madrid.
    assert send(db, mailer, TUESDAY) == 1
    assert "del 23/11/2026 al 29/11/2026" in mailer.sent[0].subject


def test_a_mail_that_fails_is_tried_again(db, world, mailer):
    company, _, ana = world
    schedule(db, company, ana, report(db, company, ana))
    mailer.fail = True
    assert send(db, mailer) == 0
    mailer.fail = False
    assert send(db, mailer) == 1


def test_a_file_too_big_is_replaced_by_the_link(db, world, mailer, monkeypatch):
    company, _, ana = world
    view = report(db, company, ana)
    schedule(db, company, ana, view)
    monkeypatch.setattr(scheduled_downloads, "MAX_ATTACHMENT", 100)

    assert send(db, mailer) == 1
    mail = mailer.sent[0]
    assert mail.attachments == ()
    assert f"/informes?vista={view.id}" in mail.text and "pesa demasiado" in mail.text


def test_it_stops_when_the_report_is_no_longer_shared_or_deleted(db, world, mailer):
    company, owner, ana = world
    theirs = report(db, company, owner, shared=True)
    schedule(db, company, ana, theirs)
    saved_views.update(db, access=access(db, company, owner), view_id=theirs.id, shared=False)
    assert db.scalars(select(ReportDownload)).all() == []

    mine = report(db, company, ana, name="Mío")
    schedule(db, company, ana, mine)
    saved_views.delete(db, access=access(db, company, ana), view_id=mine.id)
    db.expire_all()
    assert db.scalars(select(ReportDownload)).all() == []


def test_it_stops_without_the_permission_or_outside_the_company(db, world, mailer):
    company, _, ana = world
    schedule(db, company, ana, report(db, company, ana))
    membership = db.get(CompanyMembership, (company.id, ana.id))
    membership.role = Role.READER
    db.flush()
    assert send(db, mailer) == 0

    db.execute(delete(CompanyMembership).where(CompanyMembership.user_id == ana.id))
    db.expire_all()
    assert db.scalars(select(ReportDownload)).all() == []


def test_only_reports_one_can_see_and_at_most_ten(db, world, mailer, monkeypatch):
    company, owner, ana = world
    private = report(db, company, owner)
    with pytest.raises(NotFound):
        schedule(db, company, ana, private)
    panel = saved_views.create(db, access=access(db, company, ana), name="Panel",
                               screen=ViewScreen.PANEL, params={}, shared=False)
    with pytest.raises(NotFound):
        schedule(db, company, ana, panel)

    monkeypatch.setattr(scheduled_downloads, "MAX_PER_PERSON", 1)
    first = report(db, company, ana, name="Uno")
    schedule(db, company, ana, first)
    schedule(db, company, ana, first, ReportFrequency.WEEKLY)        # Cambiarlo no cuenta.
    with pytest.raises(Conflict):
        schedule(db, company, ana, report(db, company, ana, name="Dos"))


def test_a_reader_cannot_schedule(db, world):
    company, owner, ana = world
    shared = report(db, company, owner, shared=True)
    db.get(CompanyMembership, (company.id, ana.id)).role = Role.READER
    db.flush()
    with pytest.raises(AccessDenied):
        schedule(db, company, ana, shared)


def test_the_worker_sends_them_too(db, world, mailer):
    company, _, ana = world
    schedule(db, company, ana, report(db, company, ana))
    assert ReportSender(mailer, get_settings()).run_if_due(db, now=LATE) == 1


@pytest.mark.parametrize("params,anchor,expected", [
    ({"periodo": "last30"}, date(2026, 11, 30), (date(2026, 11, 1), date(2026, 11, 30))),
    ({"periodo": "last3m"}, date(2026, 11, 30), (date(2026, 8, 31), date(2026, 11, 30))),
    ({"periodo": "last12m"}, date(2026, 2, 28), (date(2025, 3, 1), date(2026, 2, 28))),
    ({"periodo": "all"}, date(2026, 11, 30), (date(2020, 5, 4), date(2026, 11, 30))),
    ({"periodo": "thisMonth"}, date(2026, 11, 29), (date(2026, 11, 1), date(2026, 11, 29))),
    ({"periodo": "lastMonth"}, date(2026, 11, 30), (date(2026, 11, 1), date(2026, 11, 30))),
    ({"periodo": "lastMonth"}, date(2026, 11, 29), (date(2026, 10, 1), date(2026, 10, 31))),
    ({"periodo": "thisYear"}, date(2026, 2, 28), (date(2025, 4, 1), date(2026, 2, 28))),
    ({"desde": "2026-01-01", "hasta": "2026-01-31"}, date(2026, 11, 30),
     (date(2026, 1, 1), date(2026, 1, 31))),
])
def test_the_saved_period_is_counted_up_to_the_end_of_the_sent_one(params, anchor, expected):
    # El año de la empresa de la prueba empieza en abril.
    assert scheduled_downloads.resolve_period(params, anchor, date(2020, 5, 4), 4) == expected


def test_the_excel_compares_with_the_other_period_of_each_mail(db, world, mailer):
    """D120: «el periodo anterior» se cuenta desde el que se envía, no desde el día en que se guardó."""
    company, _, ana = world
    params = PARAMS | {"periodo": "lastMonth", "comparar": "fechas", "comparar_desde": "2026-10-01",
                       "comparar_hasta": "2026-10-31"}
    schedule(db, company, ana, report(db, company, ana, params=params))

    assert send(db, mailer) == 1
    header, row, total = sheet(mailer.sent[0])
    assert header[:5] == ("Mes", "Comparado con", "Ventas netas", "Ventas netas (antes)",
                          "Ventas netas (diferencia)")
    assert row[:5] == ("noviembre de 2026", "octubre de 2026", 150, 100, 50)
    assert total[2:5] == (150, 100, 50)
    assert "Se compara con el periodo del 01/10/2026 al 31/10/2026." in mailer.sent[0].text


def test_the_saved_comparison_follows_the_period():
    compare = scheduled_downloads._compare
    assert compare({"comparar": "anterior"}).kind == "previous"
    assert compare({"comparar": "anual"}).kind == "year"
    assert compare({}) is None and compare({"comparar": "fechas"}) is None
