"""Los nombres de los clientes que hay en la pantalla (D142). Aparte de los análisis, que se
guardan y que puede leer un asistente."""

from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import CompanyAccessDep, SessionDep
from app.services import customer_names

router = APIRouter(prefix="/companies/{company_id}", tags=["clientes"])


class NamesIn(BaseModel):
    customers: Annotated[list[Annotated[str, Field(max_length=500)]], Field(max_length=customer_names.MAX_REFS)]


class NamesOut(BaseModel):
    names: dict[str, str]       # Código -> nombre. Solo los que lo tienen.


@router.post("/customer-names", response_model=NamesOut)
def get_customer_names(data: NamesIn, access: CompanyAccessDep, session: SessionDep):
    """Va por POST para que los códigos, que pueden ser correos, no queden en los registros."""
    return NamesOut(names=customer_names.names_of(session, access=access, refs=data.customers))
