"""Endpoints de perfiles de importación."""

import uuid
from dataclasses import replace

from fastapi import APIRouter, status

from app.i18n import _
from app.api.deps import CompanyAccessDep, CurrentUser, SessionDep
from app.schemas.profile import (AutoConfirmIn, ProfileListItemOut, ProfileOut, ProfileSummaryOut,
                                 ProfileTemplateOut)
from app.services import profiles
from app.services.imports.profile import ImportProfile
from app.services.imports.templates import GUIDES, Guide

router = APIRouter(tags=["perfiles"])


def _guide(key: str) -> Guide | None:
    """La guía de la plantilla, en el idioma de quien la pide."""
    found = GUIDES.get(key)
    return found and replace(found, steps=tuple(map(_, found.steps)),
                             missing=tuple(map(_, found.missing)))


@router.get("/profile-templates", response_model=list[ProfileTemplateOut])
def list_templates(user: CurrentUser):
    """Perfiles incluidos con la aplicación, para crear a partir de ellos los de una empresa."""
    return [ProfileTemplateOut(key=key, definition=definition, guide=_guide(key))
            for key, definition in profiles.list_templates()]


@router.get("/companies/{company_id}/profiles", response_model=list[ProfileListItemOut])
def list_profiles(access: CompanyAccessDep, session: SessionDep, include_archived: bool = False):
    """Los perfiles de la empresa. Los archivados (D63), solo con `include_archived`."""
    return profiles.describe_profiles(session, access=access, include_archived=include_archived)


@router.post("/companies/{company_id}/profiles", response_model=ProfileOut,
             status_code=status.HTTP_201_CREATED)
def create_profile(definition: ImportProfile, access: CompanyAccessDep, session: SessionDep):
    return profiles.create_profile(session, access=access, profile=definition)


@router.get("/companies/{company_id}/profiles/{profile_id}", response_model=ProfileOut)
def get_profile(profile_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Un perfil con su definición. 409 si se guardó con algo que ya no se admite."""
    row = profiles.get_profile(session, access=access, profile_id=profile_id)
    if profiles.parse_definition(row) is None:
        raise profiles.ProfileInvalid()
    return row


@router.put("/companies/{company_id}/profiles/{profile_id}", response_model=ProfileOut)
def update_profile(profile_id: uuid.UUID, definition: ImportProfile,
                   access: CompanyAccessDep, session: SessionDep):
    """Sustituye la definición. Las cargas ya hechas conservan su propia copia del perfil."""
    return profiles.update_profile(session, access=access, profile_id=profile_id,
                                   profile=definition)


@router.delete("/companies/{company_id}/profiles/{profile_id}",
               status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(profile_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Borra un perfil. Si alguna carga lo usó, 409: hay que archivarlo (D63)."""
    profiles.delete_profile(session, access=access, profile_id=profile_id)


@router.post("/companies/{company_id}/profiles/{profile_id}/archive",
             response_model=ProfileSummaryOut)
def archive_profile(profile_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Archiva un perfil: deja de ofrecerse al importar y el historial lo conserva.

    La respuesta no lleva la definición: también se archiva uno que ya no es válido."""
    return profiles.set_archived(session, access=access, profile_id=profile_id, archived=True)


@router.put("/companies/{company_id}/profiles/{profile_id}/auto-confirm",
            response_model=ProfileSummaryOut)
def set_auto_confirm(profile_id: uuid.UUID, data: AutoConfirmIn, access: CompanyAccessDep,
                     session: SessionDep):
    """Si las cargas de este perfil se confirman solas cuando no hay nada que mirar (D138)."""
    return profiles.set_auto_confirm(session, access=access, profile_id=profile_id,
                                     enabled=data.enabled)


@router.post("/companies/{company_id}/profiles/{profile_id}/restore",
             response_model=ProfileSummaryOut)
def restore_profile(profile_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Recupera un perfil archivado."""
    return profiles.set_archived(session, access=access, profile_id=profile_id, archived=False)
