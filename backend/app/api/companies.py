"""Endpoints de empresas."""

from fastapi import APIRouter

from app.api.deps import CompanyAccessDep, SessionDep
from app.models import Company
from app.schemas.company import CompanyOut

router = APIRouter(prefix="/companies", tags=["empresas"])


@router.get("/{company_id}", response_model=CompanyOut)
def get_company(access: CompanyAccessDep, session: SessionDep) -> CompanyOut:
    company = session.get(Company, access.company_id)
    return CompanyOut(id=company.id, name=company.name, role=access.role)
