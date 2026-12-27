"""Endpoints de las invitaciones (D44).

El propietario invita, lista y revoca dentro de su empresa. Quien recibe el enlace
lo abre y lo acepta sin sesión: lo protege el propio enlace, de un solo uso.
"""

import logging
import uuid

from fastapi import APIRouter, HTTPException, Request, Response, status

from app import i18n
from app.api.auth import LOGIN_RESPONSES, logged_in
from app.api.deps import CompanyAccessDep, MailerDep, SessionDep
from app.api.login_throttle import LoginThrottle, LoginThrottleDep
from app.core.config import get_settings
from app.i18n import _, texts
from app.models import Role
from app.schemas.auth import SecondStepOut, UserOut
from app.schemas.invitation import (InvitationAccept, InvitationCreate, InvitationCreatedOut,
                                    InvitationInfoOut, InvitationOut, InvitationRegister,
                                    InvitationToken)
from app.services import auth, companies, invitations
from app.services.mail import Mailer, MailError, invitation_mail

router = APIRouter(tags=["invitaciones"])
logger = logging.getLogger(__name__)

# Con el registro abierto (D94), invitar es enviar correos a quien uno quiera desde nuestra
# dirección. En las empresas en prueba, hasta aquí cada día y por persona que invita.
TRIAL_INVITATIONS_PER_DAY = 20

ROLE_NAMES = texts({Role.OWNER: "Propietario", Role.ADMIN: "Administrador", Role.ANALYST: "Analista",
                    Role.READER: "Lector"})


@router.post("/companies/{company_id}/invitations", response_model=InvitationCreatedOut,
             status_code=status.HTTP_201_CREATED)
def post_invitation(data: InvitationCreate, request: Request, access: CompanyAccessDep,
                    session: SessionDep, mailer: MailerDep):
    """Invita a un email con un rol: se lo envía por correo, si hay correo configurado
    (D59), y devuelve el token del enlace, solo esta vez.
    Invitar otra vez al mismo email sustituye el enlace anterior. Solo el propietario.
    En una empresa en prueba, demasiadas en un día responden 429 (D94)."""
    if access.trial is not None:
        throttle: LoginThrottle = request.app.state.trial_invitations
        if not throttle.claim(str(access.user_id)):
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                                _("Durante la prueba se pueden enviar {max} invitaciones al día: "
                                  "espera a mañana para enviar más.", max=TRIAL_INVITATIONS_PER_DAY),
                                headers={"Retry-After": str(throttle.retry_after(str(access.user_id)))})
    created = invitations.create_invitation(session, access=access, email=data.email,
                                            role=data.role)
    company_name = companies.get_company(session, access=access).name
    # En el idioma de quien la recibe, si ya tiene cuenta; si no, en el de quien invita (D119).
    language = auth.language_of(session, data.email) or i18n.language()
    session.commit()        # La conexión no espera al servidor de correo.
    return InvitationCreatedOut(**_fields(created.invitation), token=created.token,
                                email_status=_send(mailer, created, company_name, language))


def _send(mailer: Mailer | None, created: invitations.CreatedInvitation, company: str,
          language: str) -> str:
    """Un fallo del correo no anula la invitación: el propietario puede entregar el enlace."""
    if mailer is None:
        return "not_configured"
    invitation = created.invitation
    try:
        with i18n.use(language):
            mail = invitation_mail(get_settings(), to=invitation.email, company=company,
                                   invited_by=invitation.invited_by_name,
                                   role=ROLE_NAMES[invitation.role], token=created.token)
        mailer.send(mail)
    except MailError as exc:
        logger.error("No se pudo enviar el correo de una invitación: %s", exc)
        return "failed"
    return "sent"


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
    return logged_in(session, response, result)


@router.post("/invitations/accept", response_model=UserOut | SecondStepOut, responses=LOGIN_RESPONSES)
def accept(data: InvitationAccept, response: Response, session: SessionDep,
           throttle: LoginThrottleDep):
    """Entra con la cuenta del email invitado y la une a la empresa. Con una contraseña
    incorrecta responde como el login: 401, siempre con el mismo mensaje. Con la verificación
    en dos pasos, 202: la acepta POST /auth/login/code (D95)."""
    try:
        with throttle:
            result = invitations.accept(session, data.token, password=data.password)
    except auth.LoginFailed as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from None
    return logged_in(session, response, result)


def _fields(invitation: invitations.PendingInvitation) -> dict:
    return {name: getattr(invitation, name) for name in InvitationOut.model_fields}
