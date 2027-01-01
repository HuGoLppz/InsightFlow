"""Avisar de los errores por correo (D148)."""

from fastapi.testclient import TestClient

from app.api.observability import RequestLogMiddleware
from app.services.error_mail import AGAIN_AFTER_S, MAX_PER_HOUR, ErrorReporter
from app.services.mail import MailError
from fastapi import FastAPI


class Mailbox:
    def __init__(self, fails=False):
        self.sent, self.fails = [], fails

    def send(self, mail):
        if self.fails:
            raise MailError("caído")
        self.sent.append(mail)


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def boom(kind=ValueError):
    try:
        raise kind("el cliente ana@example.com debe 300 €")
    except Exception as error:      # noqa: BLE001
        return error


def test_it_says_where_but_not_the_data():
    box = Mailbox()
    assert ErrorReporter(box, "yo@example.com").report(boom(), where="GET /x", reference="r-1", wait=True)
    [mail] = box.sent
    assert mail.to == "yo@example.com" and "ValueError en GET /x" in mail.subject
    assert "r-1" in mail.text and "test_error_mail.py" in mail.text
    assert "ana@example.com" not in mail.text and "300" not in mail.text


def test_the_same_failure_once_an_hour_and_a_limit():
    box, clock = Mailbox(), Clock()
    reporter = ErrorReporter(box, "yo@example.com", clock=clock)
    error = boom()
    assert reporter.report(error, where="a", wait=True)
    assert not reporter.report(error, where="a", wait=True)
    clock.now = AGAIN_AFTER_S + 1
    assert reporter.report(error, where="a", wait=True)
    kinds = [type(f"Error{n}", (Exception,), {}) for n in range(MAX_PER_HOUR + 5)]
    assert sum(reporter.report(boom(k), where="a", wait=True) for k in kinds) == MAX_PER_HOUR - 1


def test_a_broken_mail_server_does_not_break_anything():
    assert ErrorReporter(Mailbox(fails=True), "yo@example.com").report(boom(), where="a", wait=True)


def test_the_api_reports_an_unexpected_error_without_the_identifiers():
    box, app = Mailbox(), FastAPI()
    reporter = ErrorReporter(box, "yo@example.com")
    app.add_middleware(RequestLogMiddleware, reporter=reporter)

    @app.get("/companies/{company_id}/x")
    def explode(company_id: str):
        raise RuntimeError(company_id)

    response = TestClient(app, raise_server_exceptions=False).get("/companies/secreta/x")
    assert response.status_code == 500
    for _ in range(100):
        if box.sent:
            break
        import time
        time.sleep(0.02)
    assert "GET /companies/{company_id}/x" in box.sent[0].subject and "secreta" not in box.sent[0].text
