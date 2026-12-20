"""Endpoints de empresas."""

from fastapi import APIRouter, status

from app.api.deps import CompanyAccessDep, CurrentUser, SessionDep
from app.schemas.company import CompanyCreate, CompanyOut, CompanyUpdate
from app.services import companies

router = APIRouter(prefix="/companies", tags=["empresas"])


@router.get("", response_model=list[CompanyOut])
def list_companies(user: CurrentUser, session: SessionDep):
    """Las empresas del usuario actual, con su rol en cada una."""
    return companies.list_user_companies(session, user_id=user.id)


@router.post("", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def post_company(data: CompanyCreate, user: CurrentUser, session: SessionDep):
    """Crea una empresa; el usuario actual queda como propietario."""
    return companies.create_company(session, user_id=user.id, name=data.name,
                                    timezone=data.timezone)


@router.get("/{company_id}", response_model=CompanyOut)
def get_company(access: CompanyAccessDep, session: SessionDep):
    return companies.get_company(session, access=access)


@router.patch("/{company_id}", response_model=CompanyOut)
def patch_company(data: CompanyUpdate, access: CompanyAccessDep, session: SessionDep):
    """Cambia el nombre o la zona horaria (propietario y administrador) y si los
    analistas pueden importar (solo el propietario, D49)."""
    return companies.update_company(session, access=access, name=data.name,
                                    timezone=data.timezone,
                                    analysts_can_import=data.analysts_can_import)
