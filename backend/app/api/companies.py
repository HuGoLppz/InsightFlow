"""Endpoints de empresas."""

from fastapi import APIRouter, HTTPException, Request, status

from app.i18n import _
from app.api.deps import CompanyAccessDep, CurrentUser, SessionDep, StorageDep
from app.api.login_throttle import LoginThrottle
from app.schemas.company import CompanyCreate, CompanyOut, CompanyOverviewOut, CompanyUpdate
from app.services import companies, company_overview, example_company

router = APIRouter(prefix="/companies", tags=["empresas"])


@router.get("", response_model=list[CompanyOut])
def list_companies(user: CurrentUser, session: SessionDep):
    """Las empresas del usuario actual, con su rol en cada una."""
    return companies.list_user_companies(session, user_id=user.id)


@router.get("/overview", response_model=list[CompanyOverviewOut])
def get_overview(user: CurrentUser, session: SessionDep):
    """Las ventas del último mes completo de cada empresa del usuario actual, sin sumarlas."""
    return company_overview.of_user(session, user_id=user.id)


@router.post("", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def post_company(data: CompanyCreate, user: CurrentUser, session: SessionDep):
    """Crea una empresa; el usuario actual queda como propietario."""
    return companies.create_company(session, user_id=user.id, name=data.name,
                                    timezone=data.timezone)


@router.post("/example", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def post_example_company(request: Request, user: CurrentUser, session: SessionDep,
                         storage: StorageDep):
    """Crea la empresa de ejemplo, con sus ventas inventadas ya importadas (D92). Si el usuario
    ya tiene la suya, devuelve esa. Tarda unos segundos."""
    # Cuesta como una importación de varios miles de líneas: con límite por persona.
    throttle: LoginThrottle = request.app.state.example_companies
    if not throttle.claim(str(user.id)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            _("Has creado la empresa de ejemplo demasiadas veces seguidas: espera "
                            "un rato y vuelve a probar."),
                            headers={"Retry-After": str(throttle.retry_after(str(user.id)))})
    return example_company.create(session, user_id=user.id, storage=storage)


@router.delete("/{company_id}/example", status_code=status.HTTP_204_NO_CONTENT)
def delete_example_company(access: CompanyAccessDep, session: SessionDep, storage: StorageDep):
    """Borra al momento una empresa de ejemplo, sin contraseña ni margen (D92). Solo su
    propietario. Cualquier otra empresa responde 409 y no se toca."""
    example_company.delete(session, access=access, storage=storage)


@router.get("/{company_id}", response_model=CompanyOut)
def get_company(access: CompanyAccessDep, session: SessionDep):
    return companies.get_company(session, access=access)


@router.patch("/{company_id}", response_model=CompanyOut)
def patch_company(data: CompanyUpdate, access: CompanyAccessDep, session: SessionDep):
    """Cambia el nombre o la zona horaria (propietario y administrador) y si los
    analistas pueden importar (solo el propietario, D49)."""
    return companies.update_company(session, access=access, name=data.name,
                                    timezone=data.timezone, week_start=data.week_start,
                                    year_start_month=data.year_start_month,
                                    analysts_can_import=data.analysts_can_import)
