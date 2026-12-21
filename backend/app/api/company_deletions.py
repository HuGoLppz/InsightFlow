"""Endpoints para borrar una empresa y para arrepentirse a tiempo (D61)."""

import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CompanyAccessDep, CurrentUser, SessionDep
from app.schemas.company_deletion import CompanyDeletionIn, PendingDeletionOut
from app.services import auth, company_deletion

router = APIRouter(tags=["empresas"])


@router.post("/companies/{company_id}/deletion", response_model=PendingDeletionOut,
             status_code=status.HTTP_202_ACCEPTED)
def delete_company(data: CompanyDeletionIn, access: CompanyAccessDep, user: CurrentUser,
                   session: SessionDep):
    """Cierra la empresa para todos y la borra a los 7 días. Solo el propietario, con su
    contraseña y el nombre de la empresa."""
    try:
        return company_deletion.request_deletion(session, access=access, user=user,
                                                 password=data.password, name=data.name)
    except (auth.WrongPassword, company_deletion.WrongName) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None


@router.get("/company-deletions", response_model=list[PendingDeletionOut])
def list_deletions(user: CurrentUser, session: SessionDep):
    """Las empresas de las que el usuario es propietario y que aún puede recuperar."""
    return company_deletion.list_pending(session, user_id=user.id)


@router.delete("/company-deletions/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_deletion(company_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    """Cancela el borrado: la empresa vuelve a estar como antes. Solo un propietario."""
    company_deletion.cancel_deletion(session, user_id=user.id, company_id=company_id)
