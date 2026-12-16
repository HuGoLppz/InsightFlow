"""Endpoints de empresas."""

from fastapi import APIRouter, status

from app.api.deps import CompanyAccessDep, CurrentUser, SessionDep
from app.models import Company
from app.schemas.company import CompanyCreate, CompanyOut
from app.services.companies import create_company, list_user_companies

router = APIRouter(prefix="/companies", tags=["empresas"])


@router.get("", response_model=list[CompanyOut])
def list_companies(user: CurrentUser, session: SessionDep):
    """Las empresas del usuario actual, con su rol en cada una."""
    return list_user_companies(session, user_id=user.id)


@router.post("", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def post_company(data: CompanyCreate, user: CurrentUser, session: SessionDep):
    """Crea una empresa; el usuario actual queda como propietario."""
    return create_company(session, user_id=user.id, name=data.name)


@router.get("/{company_id}", response_model=CompanyOut)
def get_company(access: CompanyAccessDep, session: SessionDep):
    company = session.get(Company, access.company_id)
    return CompanyOut(id=company.id, name=company.name, role=access.role)
