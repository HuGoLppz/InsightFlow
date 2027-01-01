"""Dependencias comunes de los endpoints: sesión, usuario actual y acceso a una empresa."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app import i18n
from app.core.config import get_settings
from app.db.engine import get_engine
from app.db.tenancy import enter_company
from app.i18n import N_, _
from app.models import User
from app.services import auth
from app.services.access import AccessDenied, CompanyAccess, require_access
from app.services.mail import Mailer, mailer_from_settings
from app.services.storage import Storage, storage_from_settings


def get_session() -> Iterator[Session]:
    """Una sesión por petición, que se cierra al terminar."""
    with Session(get_engine()) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


SESSION_COOKIE = "insightflow_session"
READS_BY_POST = "/customer-names"       # No cambia nada: va por POST para no dejar rastro (D142).
NOT_LOGGED_IN = N_("Inicia sesión para continuar.")
READ_ONLY = N_("Esta es la cuenta compartida de la demostración: solo puede consultar.")


def get_session_token(request: Request) -> str:
    """El token de la cookie de sesión (T33); vacío si no la hay."""
    return request.cookies.get(SESSION_COOKIE, "")


SessionTokenDep = Annotated[str, Depends(get_session_token)]


def get_current_user(request: Request, session: SessionDep, token: SessionTokenDep) -> User:
    """El usuario de la sesión abierta en este navegador (D33). Sin sesión válida, 401.

    Todos los endpoints de datos dependen de esta función: ninguno responde sin sesión.
    Por eso se frena aquí a la cuenta compartida de una demo (D66): también en los
    endpoints que se añadan después. Cerrar la sesión no pasa por aquí.
    """
    user = auth.resolve(session, token)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _(NOT_LOGGED_IN))
    # La compartida no guarda idioma: es de muchos. Vale el del navegador (D119).
    shared = auth.is_shared_account(get_settings(), user.email)
    if not shared:
        i18n.adopt(user.language)
    if request.method not in ("GET", "HEAD") and shared and not request.url.path.endswith(READS_BY_POST):
        raise HTTPException(status.HTTP_403_FORBIDDEN, _(READ_ONLY))
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_company_access(company_id: uuid.UUID, user: CurrentUser,
                       session: SessionDep) -> CompanyAccess:
    """Acceso del usuario a la empresa de la ruta (D14).

    Una empresa ajena responde igual que una inexistente, 404, para no revelar
    qué empresas existen. Con acceso, el resto de la petición trabaja dentro de
    la empresa también en PostgreSQL: las políticas de seguridad a nivel de fila
    solo dejan ver y escribir sus filas (tarea E11).

    No hace falta salir de la empresa: get_session cierra la sesión al terminar,
    y el rollback acaba con el rol y la empresa, que son locales a la transacción.
    Salir aquí con otra orden fallaría si la petición dejó la transacción abortada,
    y ese error taparía el original.
    """
    try:
        access = require_access(session, user_id=user.id, company_id=company_id)
    except AccessDenied:
        raise HTTPException(status.HTTP_404_NOT_FOUND, _("Empresa no encontrada")) from None
    enter_company(session, company_id)
    return access


CompanyAccessDep = Annotated[CompanyAccess, Depends(get_company_access)]


@lru_cache
def get_storage() -> Storage:
    """Dónde se guardan los archivos originales de las cargas (D15, tarea E10).

    Uno por proceso: el cliente de S3 se reutiliza entre peticiones. Los tests lo
    sustituyen por una carpeta temporal."""
    return storage_from_settings(get_settings())


StorageDep = Annotated[Storage, Depends(get_storage)]


def get_mailer() -> Mailer | None:
    """Cómo se envía el correo, o None si no está configurado (D59)."""
    return mailer_from_settings(get_settings())


MailerDep = Annotated[Mailer | None, Depends(get_mailer)]
