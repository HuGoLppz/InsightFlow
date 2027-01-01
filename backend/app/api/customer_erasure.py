"""Borrar los datos de un cliente (D146). Propietario y administradores."""

from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import CompanyAccessDep, SessionDep, StorageDep
from app.services import customer_erasure

router = APIRouter(prefix="/companies/{company_id}", tags=["clientes"])


class CustomerErasureIn(BaseModel):
    customer: Annotated[str, Field(min_length=1, max_length=500)]


class CustomerErasedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lines: int
    batches: int
    files_pending: int


@router.post("/customer-erasure", response_model=CustomerErasedOut)
def erase_customer(data: CustomerErasureIn, access: CompanyAccessDep, session: SessionDep, storage: StorageDep):
    """Quita al cliente de sus ventas y borra los archivos que lo nombraban. No se puede deshacer."""
    return customer_erasure.erase(session, access=access, customer=data.customer, storage=storage)
