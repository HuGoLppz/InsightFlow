"""Correo de la aplicación: lo que se envía y cómo (D59)."""

import smtplib
from email import message_from_bytes, policy

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services import mail

BASE = {"_env_file": None, "postgres_user": "u", "postgres_password": "p", "postgres_db": "a",
        "postgres_test_db": "b", "app_url": "https://app.example/"}


class FakeSMTP:
    """Anota lo que haría un servidor de correo."""
    log: list = []

    def __init__(self, host, port, timeout=None, context=None):
        self.log.append(("connect", type(self).__name__, host, port, timeout))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        self.log.append(("starttls", context is not None))

    def login(self, user, password):
        self.log.append(("login", user, password))

    def send_message(self, message):
        self.log.append(("send", message))


class FakeSMTPSSL(FakeSMTP):
    pass


@pytest.fixture
def smtp(monkeypatch):
    FakeSMTP.log.clear()
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTPSSL)
    return FakeSMTP.log


def settings(**values) -> Settings:
    return Settings(**(BASE | values))


def test_without_a_mail_server_there_is_no_mailer():
    assert mail.mailer_from_settings(settings()) is None


def test_starttls_is_the_default_and_goes_before_the_password(smtp):
    mailer = mail.mailer_from_settings(settings(
        smtp_host="smtp.example", smtp_user="ana", smtp_password="clave", mail_from="no@app.example"))

    mailer.send(mail.Mail(to="b@x.example", subject="Hola", text="Texto"))

    assert [step[0] for step in smtp] == ["connect", "starttls", "login", "send"]
    assert smtp[0][1:4] == ("FakeSMTP", "smtp.example", 587)
    assert smtp[0][4]                       # Con tiempo máximo: un servidor caído no cuelga la API.
    assert smtp[1] == ("starttls", True)    # Comprueba el certificado.
    message = smtp[3][1]
    assert (message["To"], message["From"], message["Subject"]) == ("b@x.example", "no@app.example", "Hola")
    assert message.get_content().strip() == "Texto"


def test_ssl_and_a_server_without_login(smtp):
    mailer = mail.mailer_from_settings(settings(
        smtp_host="smtp.example", smtp_port=465, smtp_security="ssl", mail_from="no@app.example"))

    mailer.send(mail.Mail(to="b@x.example", subject="Hola", text="Texto"))

    assert [step[0] for step in smtp] == ["connect", "send"]
    assert smtp[0][1] == "FakeSMTPSSL"


def test_a_failure_of_the_server_is_a_mail_error(monkeypatch):
    def refuse(*args, **kwargs):
        raise ConnectionRefusedError("no responde")
    monkeypatch.setattr(smtplib, "SMTP", refuse)
    mailer = mail.mailer_from_settings(settings(smtp_host="smtp.example", mail_from="no@app.example"))

    with pytest.raises(mail.MailError):
        mailer.send(mail.Mail(to="b@x.example", subject="Hola", text="Texto"))


@pytest.mark.parametrize("values", [
    {"smtp_host": "smtp.example"},                                      # Falta el remitente.
    {"smtp_host": "smtp.example", "mail_from": "a@b.example", "smtp_user": "ana"},     # Y la contraseña.
    # Una contraseña sin cifrar por la red.
    {"smtp_host": "smtp.example", "mail_from": "a@b.example", "smtp_user": "ana", "smtp_password": "x",
     "smtp_security": "none"},
])
def test_an_incomplete_configuration_is_rejected_at_start(values):
    with pytest.raises(ValidationError):
        settings(**values)


def test_the_folder_mailer_writes_each_mail_to_a_file(tmp_path):
    mailer = mail.mailer_from_settings(settings(mail_dir=tmp_path / "correo"))

    mailer.send(mail.Mail(to="b@x.example", subject="Uno", text="ñ"))
    mailer.send(mail.Mail(to="b@x.example", subject="Dos", text="Texto"))

    files = sorted((tmp_path / "correo").glob("*.eml"))
    messages = [message_from_bytes(f.read_bytes(), policy=policy.default) for f in files]
    assert [m["Subject"] for m in messages] == ["Uno", "Dos"]
    assert messages[0].get_content().strip() == "ñ"


def test_links_use_the_configured_address_and_keep_the_token_after_the_hash():
    config = settings()

    invitation = mail.invitation_mail(config, to="b@x.example", company="Tienda\nBcc: z@x.example",
                                      invited_by="Ana", role="analista", token="tok")
    reset = mail.password_reset_mail(config, to="b@x.example", token="tok")

    assert "https://app.example/invitacion#tok" in invitation.text
    assert "\n" not in invitation.subject       # Nadie añade cabeceras desde el nombre de su empresa.
    assert "https://app.example/restablecer#tok" in reset.text
