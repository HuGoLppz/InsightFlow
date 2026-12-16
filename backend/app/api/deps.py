"""Dependencias comunes de los endpoints: sesión, usuario actual y acceso a una empresa."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.engine import get_engine
from app.models import User
from app.services.access import AccessDenied, CompanyAccess, require_access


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
    qué empresas existen.
    """
    try:
        return require_access(session, user_id=user.id, company_id=company_id)
    except AccessDenied:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa no encontrada") from None


CompanyAccessDep = Annotated[CompanyAccess, Depends(get_company_access)]


def get_storage_dir() -> Path:
    """Carpeta de los archivos originales de las cargas (D15). Los tests la sustituyen."""
    return get_settings().storage_dir


StorageDirDep = Annotated[Path, Depends(get_storage_dir)]
