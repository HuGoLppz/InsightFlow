"""Formato de las invitaciones en la API (D44)."""

import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from app.i18n import _
from app.models import Role
from app.services.auth import MIN_PASSWORD_LENGTH

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not _EMAIL.fullmatch(value):
        raise ValueError(_("escribe un email válido, como ana@empresa.com"))
    return value


Email = Annotated[str, AfterValidator(_email)]


class InvitationCreate(BaseModel):
    email: Email
    role: Role


class InvitationOut(BaseModel):
    id: uuid.UUID
    email: str
    role: Role
    invited_by_name: str | None
    created_at: datetime
    expires_at: datetime
    expired: bool


class InvitationCreatedOut(InvitationOut):
    # Para el enlace de la invitación. Solo aparece aquí: no se puede volver a ver.
    token: str
    # D59: enviada por correo, no se pudo enviar, o esta instalación no tiene correo.
    email_status: Literal["sent", "failed", "not_configured"]


# El enlace va en el cuerpo, nunca en la ruta: así no queda en los registros.
class InvitationToken(BaseModel):
    token: str


class InvitationInfoOut(BaseModel):
    # Para llevar a la empresa a quien acepta. Quien tiene el enlace ya puede entrar en ella.
    company_id: uuid.UUID
    company_name: str
    email: str
    role: Role
    expires_at: datetime


class InvitationAccept(InvitationToken):
    password: str


class InvitationRegister(InvitationToken):
    display_name: str = Field(max_length=200)
    password: str = Field(min_length=MIN_PASSWORD_LENGTH)     # D58
