"""Endpoints de los miembros de una empresa (D45 y D46)."""

import uuid

from fastapi import APIRouter, status

from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.member import MemberOut, MemberUpdate
from app.services import members

router = APIRouter(prefix="/companies/{company_id}", tags=["miembros"])


@router.get("/members", response_model=list[MemberOut])
def list_members(access: CompanyAccessDep, session: SessionDep):
    """Los miembros de la empresa, con su rol. Solo el propietario."""
    return members.list_members(session, access=access)


@router.patch("/members/{user_id}", response_model=MemberOut)
def patch_member(user_id: uuid.UUID, data: MemberUpdate, access: CompanyAccessDep,
                 session: SessionDep):
    """Cambia el rol de un miembro. Solo el propietario; nunca deja la empresa sin
    propietario."""
    return members.change_role(session, access=access, user_id=user_id, role=data.role)


@router.delete("/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_member(user_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Quita a un miembro de la empresa; su cuenta sigue existiendo. Solo el propietario."""
    members.remove_member(session, access=access, user_id=user_id)


@router.delete("/membership", status_code=status.HTTP_204_NO_CONTENT)
def leave_company(access: CompanyAccessDep, session: SessionDep):
    """El usuario actual sale de la empresa. Cualquier miembro, salvo el último propietario."""
    members.leave(session, access=access)
