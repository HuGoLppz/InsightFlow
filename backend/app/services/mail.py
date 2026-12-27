"""Correos que envía la aplicación (D59): invitaciones, enlaces para la contraseña y para
confirmar una cuenta nueva (D94).

Tres formas de enviarlos, según .env:

- SMTP_HOST: por un servidor SMTP, el de cualquier proveedor.
- MAIL_DIR: se escriben en una carpeta, uno por archivo. Para desarrollo y para las
  pruebas de punta a punta; no sale nada del equipo.
- Ninguna: no hay correo. `mailer_from_settings` devuelve None y cada pantalla lo dice.

Los enlaces se construyen con APP_URL, nunca con la cabecera Host de la petición: quien
la falsificara podría hacer que el correo llevara a su web. El token va detrás de «#»,
que el navegador no envía a ningún servidor.
"""

from __future__ import annotations

import smtplib
import ssl
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Protocol

from app.core.config import Settings
from app.i18n import _

TIMEOUT_SECONDS = 10


class MailError(Exception):
    """El correo no se ha podido entregar al servidor."""


@dataclass(frozen=True, slots=True)
class Attachment:
    filename: str
    content: bytes
    media_type: str             # «tipo/subtipo», sin parámetros.


@dataclass(frozen=True, slots=True)
class Mail:
    to: str
    subject: str
    text: str
    html: str | None = None     # La misma información, para quien lee en HTML.
    attachments: tuple[Attachment, ...] = ()


class Mailer(Protocol):
    def send(self, mail: Mail) -> None:
        """Entrega el correo al servidor. MailError si no lo acepta o no responde."""


@dataclass(frozen=True, slots=True)
class SmtpMailer:
    host: str
    port: int
    security: str               # starttls, ssl o none.
    sender: str
    user: str | None = None
    password: str | None = None

    def send(self, mail: Mail) -> None:
        try:
            with self._connect() as server:
                if self.security == "starttls":
                    server.starttls(context=ssl.create_default_context())
                if self.user:
                    server.login(self.user, self.password)
                server.send_message(_message(mail, self.sender))
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            # Sin el detalle del servidor: puede repetir la dirección del destinatario.
            raise MailError(f"el servidor de correo ha fallado ({type(exc).__name__})") from exc    # i18n: no (registro)

    def _connect(self) -> smtplib.SMTP:
        if self.security == "ssl":
            return smtplib.SMTP_SSL(self.host, self.port, timeout=TIMEOUT_SECONDS,
                                    context=ssl.create_default_context())
        return smtplib.SMTP(self.host, self.port, timeout=TIMEOUT_SECONDS)


@dataclass(frozen=True, slots=True)
class FolderMailer:
    folder: Path
    sender: str

    def send(self, mail: Mail) -> None:
        # El nombre empieza por la hora: al ordenarlos quedan en el orden de envío.
        name = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S%f}-{uuid.uuid4().hex[:8]}.eml"
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            (self.folder / name).write_bytes(bytes(_message(mail, self.sender)))
        except OSError as exc:
            raise MailError(f"no se pudo escribir el correo ({type(exc).__name__})") from exc    # i18n: no (registro)


def _message(mail: Mail, sender: str) -> EmailMessage:
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = sender, mail.to, mail.subject
    message.set_content(mail.text)
    if mail.html:
        message.add_alternative(mail.html, subtype="html")
    for attachment in mail.attachments:
        maintype, _, subtype = attachment.media_type.partition("/")
        message.add_attachment(attachment.content, maintype=maintype, subtype=subtype,
                               filename=attachment.filename)
    return message


def mailer_from_settings(settings: Settings) -> Mailer | None:
    if settings.smtp_host:
        password = settings.smtp_password.get_secret_value() if settings.smtp_password else None
        return SmtpMailer(host=settings.smtp_host, port=settings.smtp_port,
                          security=settings.smtp_security, sender=settings.mail_from,
                          user=settings.smtp_user, password=password)
    if settings.mail_dir:
        return FolderMailer(folder=settings.mail_dir,
                            sender=settings.mail_from or "insightflow@localhost")
    return None


def advice(error: MailError) -> str:
    """Qué mirar en .env según el fallo, para quien prueba la configuración."""
    cause = error.__cause__
    if isinstance(cause, smtplib.SMTPAuthenticationError):
        return ("No ha aceptado SMTP_USER o SMTP_PASSWORD. Muchos proveedores piden una contraseña de "     # i18n: no
                "aplicación en lugar de la normal.")
    if isinstance(cause, smtplib.SMTPSenderRefused | smtplib.SMTPRecipientsRefused | smtplib.SMTPDataError):
        return "Ha rechazado el remitente o el destinatario: comprueba que MAIL_FROM es una dirección tuya en él."      # i18n: no
    if isinstance(cause, ssl.SSLError | smtplib.SMTPNotSupportedError):
        return "Revisa SMTP_SECURITY: suele ser starttls con el puerto 587 y ssl con el 465."      # i18n: no
    if isinstance(cause, OSError):
        return "No se llega al servidor: revisa SMTP_HOST, SMTP_PORT y SMTP_SECURITY."      # i18n: no
    return ""


# --- Los correos ------------------------------------------------------------------------
#
# Salen en el idioma de ahora: quien los pide lo pone antes, con el de quien los recibe (D119).

def check_mail(settings: Settings, *, to: str) -> Mail:
    # i18n: no. Es de quien prepara el servidor (scripts/send_test_mail.py).
    return Mail(to=to, subject="Correo de prueba de InsightFlow",       # i18n: no
                text=f"""Hola:

Si lees esto, InsightFlow ya puede enviar invitaciones y enlaces para recuperar la contraseña.

Los enlaces de los correos llevarán a {settings.app_url}. Si no es la dirección de la web, cambia APP_URL en .env.
""")      # i18n: no


def invitation_mail(settings: Settings, *, to: str, company: str, invited_by: str | None,
                    role: str, token: str) -> Mail:
    company = _one_line(company)
    who = _one_line(invited_by) if invited_by else _("El propietario")
    return Mail(to=to, subject=_("Invitación a {company} en InsightFlow", company=company), text=_("""Hola:

{who} te invita a «{company}» en InsightFlow, como {role}.

Abre este enlace para aceptar la invitación. Podrás crear tu cuenta o entrar con la que ya tienes:

{link}

El enlace es personal, sirve una sola vez y caduca en 7 días. Si no esperabas esta invitación, no hagas nada.
""", who=who, company=company, role=role, link=_link(settings, "invitacion", token)))


def password_reset_mail(settings: Settings, *, to: str, token: str) -> Mail:
    return Mail(to=to, subject=_("Elige una contraseña nueva para InsightFlow"), text=_("""Hola:

Alguien ha pedido cambiar la contraseña de tu cuenta de InsightFlow. Si has sido tú, abre este enlace para elegir otra:

{link}

El enlace sirve una sola vez y caduca en una hora. Si no lo has pedido tú, no hagas nada: tu contraseña no cambia.
""", link=_link(settings, "restablecer", token)))


# Los dos del registro (D94) no llevan el nombre que se escribió: cualquiera puede poner el
# correo de otra persona, y su «nombre» sería un anuncio enviado por nosotros.

def signup_mail(settings: Settings, *, to: str, token: str) -> Mail:
    return Mail(to=to, subject=_("Confirma tu cuenta de InsightFlow"), text=_("""Hola:

Alguien ha creado una cuenta de InsightFlow con este correo. Si has sido tú, abre este enlace para confirmarla. Te pedirá la contraseña que elegiste:

{link}

El enlace sirve una sola vez y caduca en 3 días. Si no has sido tú, no hagas nada: sin confirmar, la cuenta no se crea y estos datos se borran.
""", link=_link(settings, "confirmar-cuenta", token)))


def already_registered_mail(settings: Settings, *, to: str) -> Mail:
    site = settings.app_url.rstrip("/")
    return Mail(to=to, subject=_("Ya tienes una cuenta de InsightFlow"), text=_("""Hola:

Alguien ha querido crear una cuenta de InsightFlow con este correo, pero ya tienes una cuenta. Si has sido tú, entra aquí:

{login}

Si no recuerdas la contraseña, elige otra en {forgot}

Si no has sido tú, no hagas nada: tu cuenta no ha cambiado.
""", login=f"{site}/entrar", forgot=f"{site}/olvide"))


def _link(settings: Settings, page: str, token: str) -> str:
    return f"{settings.app_url.rstrip('/')}/{page}#{token}"


def _one_line(text: str) -> str:
    return " ".join(text.split())
