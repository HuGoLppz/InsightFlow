"""Envía un correo de prueba con la configuración de .env, para comprobar que llega (D71).

Uso (desde backend/ con el entorno virtual activado):

    python scripts/send_test_mail.py tu-direccion@example.com

Cómo rellenar SMTP_* y MAIL_FROM: docs/MAIL_AND_BACKUPS.md.
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from pydantic import ValidationError  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services import mail  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Envía un correo de prueba.")
    parser.add_argument("to", metavar="direccion", help="a quién se envía")
    to = parser.parse_args().to
    try:
        settings = get_settings()
    except ValidationError as exc:
        # Solo los mensajes: el error completo repetiría los valores, contraseñas incluidas.
        sys.exit("Error en .env: " + "; ".join(error["msg"] for error in exc.errors(include_input=False)))
    mailer = mail.mailer_from_settings(settings)
    if mailer is None:
        sys.exit("El correo no está configurado: rellena SMTP_HOST y MAIL_FROM en .env.")
    try:
        mailer.send(mail.check_mail(settings, to=to))
    except mail.MailError as exc:
        sys.exit(f"Error: {exc}. {mail.advice(exc)}".rstrip())
    if isinstance(mailer, mail.FolderMailer):
        print(f"Correo escrito en {mailer.folder}: con MAIL_DIR no sale nada de este equipo.")
    else:
        print("El servidor ha aceptado el correo. Mira si ha llegado, también en la carpeta de spam.")


if __name__ == "__main__":
    main()
