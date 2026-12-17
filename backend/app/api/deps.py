"""Dependencias comunes de los endpoints: sesión, usuario actual y acceso a una empresa."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.engine import get_engine
from app.db.tenancy import enter_company
from app.models import User
from app.services.access import AccessDenied, CompanyAccess, require_access
from app.services.storage import Storage, storage_from_settings


def get_session() -> Iterator[Session]:
    """Una sesión por petición, que se cierra al terminar."""
    with Session(get_engine()) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def get_current_user(session: SessionDep) -> User:
    """El usuario que hace la petición.

    D21: hasta que haya login (Etapa 6), siempre es el usuario de desarrollo de
    .env. Con login, esta función leerá la sesión y los endpoints no cambiarán.
    """
    email = get_settings().dev_user_email
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"No existe el usuario de desarrollo «{email}». "
            "Créalo desde backend/ con «python scripts/seed_dev.py».")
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
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa no encontrada") from None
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
