"""Endpoints de perfiles de importación."""

import uuid

from fastapi import APIRouter, status

from app.api.deps import CompanyAccessDep, CurrentUser, SessionDep
from app.schemas.profile import ProfileOut, ProfileSummaryOut, ProfileTemplateOut
from app.services import profiles
from app.services.imports.profile import ImportProfile

router = APIRouter(tags=["perfiles"])


@router.get("/profile-templates", response_model=list[ProfileTemplateOut])
def list_templates(user: CurrentUser):
    """Perfiles incluidos con la aplicación, para crear a partir de ellos los de una empresa."""
    return [ProfileTemplateOut(key=key, definition=definition)
            for key, definition in profiles.list_templates()]


@router.get("/companies/{company_id}/profiles", response_model=list[ProfileSummaryOut])
def list_profiles(access: CompanyAccessDep, session: SessionDep):
    return profiles.list_profiles(session, access=access)


@router.post("/companies/{company_id}/profiles", response_model=ProfileOut,
             status_code=status.HTTP_201_CREATED)
def create_profile(definition: ImportProfile, access: CompanyAccessDep, session: SessionDep):
    return profiles.create_profile(session, access=access, profile=definition)


@router.get("/companies/{company_id}/profiles/{profile_id}", response_model=ProfileOut)
def get_profile(profile_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    return profiles.get_profile(session, access=access, profile_id=profile_id)


@router.put("/companies/{company_id}/profiles/{profile_id}", response_model=ProfileOut)
def update_profile(profile_id: uuid.UUID, definition: ImportProfile,
                   access: CompanyAccessDep, session: SessionDep):
    """Sustituye la definición. Las cargas ya hechas conservan su propia copia del perfil."""
    return profiles.update_profile(session, access=access, profile_id=profile_id,
                                   profile=definition)
