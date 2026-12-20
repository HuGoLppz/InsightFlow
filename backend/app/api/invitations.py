"""Endpoints de las invitaciones (D44).

El propietario invita, lista y revoca dentro de su empresa. Quien recibe el enlace
lo abre y lo acepta sin sesión: lo protege el propio enlace, de un solo uso.
"""

import uuid

from fastapi import APIRouter, HTTPException, Response, status

from app.api.auth import set_session_cookie
from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.auth import UserOut
from app.schemas.invitation import (InvitationAccept, InvitationCreate, InvitationCreatedOut,
                                    InvitationInfoOut, InvitationOut, InvitationRegister,
                                    InvitationToken)
from app.services import auth, invitations

router = APIRouter(tags=["invitaciones"])


@router.post("/companies/{company_id}/invitations", response_model=InvitationCreatedOut,
             status_code=status.HTTP_201_CREATED)
def post_invitation(data: InvitationCreate, access: CompanyAccessDep, session: SessionDep):
    """Invita a un email con un rol. Devuelve el token del enlace, solo esta vez.
    Invitar otra vez al mismo email sustituye el enlace anterior. Solo el propietario."""
    created = invitations.create_invitation(session, access=access, email=data.email,
                                            role=data.role)
    return InvitationCreatedOut(**_fields(created.invitation), token=created.token)


@router.get("/companies/{company_id}/invitations", response_model=list[InvitationOut])
def list_invitations(access: CompanyAccessDep, session: SessionDep):
    """Las invitaciones sin aceptar, también las caducadas. Solo el propietario."""
    return [_fields(i) for i in invitations.list_invitations(session, access=access)]


@router.delete("/companies/{company_id}/invitations/{invitation_id}",
               status_code=status.HTTP_204_NO_CONTENT)
def delete_invitation(invitation_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Revoca una invitación: su enlace deja de valer. Solo el propietario."""
    invitations.revoke_invitation(session, access=access, invitation_id=invitation_id)


@router.post("/invitations/info", response_model=InvitationInfoOut)
def invitation_info(data: InvitationToken, session: SessionDep):
    """A qué empresa y con qué rol invita un enlace. Sin sesión."""
    return invitations.describe(session, data.token)


@router.post("/invitations/register", response_model=UserOut,
             status_code=status.HTTP_201_CREATED)
def register(data: InvitationRegister, response: Response, session: SessionDep):
    """Crea la cuenta del email invitado, entra en la empresa y deja la sesión iniciada.
    Si el email ya tiene cuenta, 409: hay que aceptar con la contraseña."""
    result = invitations.register(session, data.token, display_name=data.display_name,
                                  password=data.password)
    set_session_cookie(response, result.token)
    return result.user


@router.post("/invitations/accept", response_model=UserOut)
def accept(data: InvitationAccept, response: Response, session: SessionDep):
    """Entra con la cuenta del email invitado y la une a la empresa. Con una contraseña
    incorrecta responde como el login: 401, siempre con el mismo mensaje."""
    try:
        result = invitations.accept(session, data.token, password=data.password)
    except auth.LoginFailed as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from None
    set_session_cookie(response, result.token)
    return result.user


def _fields(invitation: invitations.PendingInvitation) -> dict:
    return {name: getattr(invitation, name) for name in InvitationOut.model_fields}
