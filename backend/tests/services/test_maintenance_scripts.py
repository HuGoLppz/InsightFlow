"""Scripts de mantenimiento (D71): la copia programada se apunta y el correo de prueba explica sus fallos."""

import importlib.util
import smtplib
import ssl
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.services import backup, mail

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(f"script_{name}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def settings(tmp_path):
    return get_settings().model_copy(update={
        "backup_dir": tmp_path / "copias", "smtp_host": None, "mail_dir": None, "mail_from": None})


# --- Copia programada ------------------------------------------------------------------

@pytest.fixture
def script(monkeypatch, settings):
    module = load("backup")
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr("sys.argv", ["backup.py", "crear", "--registro"])
    return module


def log_of(settings):
    return (settings.backup_dir / "registro.log").read_text(encoding="utf-8").splitlines()


def test_each_copy_adds_a_line_to_the_log(monkeypatch, script, settings):
    monkeypatch.setattr(script, "create_copy", lambda _: ["Copia X creada.", "Copia W borrada: ha caducado."])
    script.main()
    script.main()
    assert len(log_of(settings)) == 2
    assert log_of(settings)[0].endswith("  Copia X creada. Copia W borrada: ha caducado.")


@pytest.mark.parametrize("error, text", [
    (backup.BackupError("Docker no está\nen marcha"), "ERROR: Docker no está en marcha"),
    (OSError("disco lleno"), "ERROR: OSError: disco lleno"),
])
def test_a_failed_copy_is_written_down_and_fails(monkeypatch, script, settings, error, text):
    def fail(_):
        raise error
    monkeypatch.setattr(script, "create_copy", fail)
    with pytest.raises(SystemExit) as stop:
        script.main()
    assert stop.value.code == 1
    assert log_of(settings)[0].endswith(text)


def test_the_list_shows_the_healthy_copies_and_says_which_one_is_broken(monkeypatch, script, settings, capsys):
    healthy, broken = (settings.backup_dir / name for name in ("20261221T031500Z", "20261222T031500Z"))
    for folder in (healthy, broken):
        folder.mkdir(parents=True)
        (folder / "database.dump").write_bytes(b"volcado")
    (healthy / "manifest.json").write_text('{"files": {}}', encoding="utf-8")
    (broken / "manifest.json").write_text("{", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["backup.py", "listar"])
    script.main()

    first, second = capsys.readouterr().out.splitlines()
    assert first.startswith("20261221T031500Z") and "0 archivos originales" in first
    assert "20261222T031500Z no se puede leer" in second


# --- Correo de prueba ------------------------------------------------------------------

def run_mail(monkeypatch, settings, mailer=None):
    module = load("send_test_mail")
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    if mailer:
        monkeypatch.setattr(mail, "mailer_from_settings", lambda _: mailer)
    monkeypatch.setattr("sys.argv", ["send_test_mail.py", "ana@example.com"])
    module.main()


def test_the_test_mail_goes_to_the_given_address(monkeypatch, settings, tmp_path, capsys):
    settings = settings.model_copy(update={"mail_dir": tmp_path / "correos", "app_url": "https://web.example"})
    run_mail(monkeypatch, settings)
    (written,) = (tmp_path / "correos").iterdir()
    assert b"To: ana@example.com" in written.read_bytes()
    assert "no sale nada" in capsys.readouterr().out


def test_without_configuration_it_says_what_is_missing(monkeypatch, settings):
    with pytest.raises(SystemExit, match="SMTP_HOST"):
        run_mail(monkeypatch, settings)


@pytest.mark.parametrize("cause, hint", [
    (smtplib.SMTPAuthenticationError(535, b"secreto"), "contraseña de aplicación"),
    (smtplib.SMTPSenderRefused(550, b"no", "x@example.com"), "MAIL_FROM"),
    (ssl.SSLError("wrong version"), "SMTP_SECURITY"),
    (TimeoutError(), "SMTP_HOST"),
    (smtplib.SMTPServerDisconnected(), "SMTP_SECURITY"),
])
def test_a_failure_says_what_to_check_without_the_server_reply(monkeypatch, settings, cause, hint):
    class Broken:
        def send(self, _):
            raise mail.MailError("el servidor de correo ha fallado") from cause
    with pytest.raises(SystemExit) as stop:
        run_mail(monkeypatch, settings, Broken())
    assert hint in stop.value.code and "secreto" not in stop.value.code
