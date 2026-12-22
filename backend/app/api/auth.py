"""Login, cierre de sesión y cambio de contraseña (Etapa 6, D33 y T33).

La sesión va en una cookie HttpOnly: el código de la página no puede leerla, y el
navegador no la envía en un POST que viene de otra web (SameSite=Lax).
"""

import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, CurrentUser, MailerDep, SessionDep, SessionTokenDep
from app.api.login_throttle import LoginThrottleDep
from app.core.config import get_settings
from app.schemas.auth import (AccountDeletionIn, LoginIn, PasswordChangeIn, PasswordForgotIn,
                              PasswordResetIn, UserOut)
from app.services import accounts, auth, password_reset
from app.services.mail import Mailer, MailError, password_reset_mail

router = APIRouter(prefix="/auth", tags=["sesión"])
logger = logging.getLogger(__name__)

NO_MAIL = ("Esta instalación no puede enviar correos. Pide al administrador de InsightFlow que "
           "te ponga otra contraseña.")


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, response: Response, session: SessionDep, throttle: LoginThrottleDep):
    """Inicia sesión. Con email o contraseña incorrectos, o con la cuenta en espera
    tras 5 fallos, responde 401 siempre con el mismo mensaje. Con demasiados
    fallos desde la misma dirección, 429 (T40)."""
    try:
        with throttle:
            # La contraseña de la cuenta compartida es pública: la espera tras 5 fallos solo
            # serviría para que cualquiera la cerrara a los demás (D66).
            result = auth.login(session, email=data.email, password=data.password,
                                lockout=not auth.is_shared_account(get_settings(), data.email))
    except auth.LoginFailed as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from None
    set_session_cookie(response, result.token)
    return result.user


def set_session_cookie(response: Response, token: str) -> None:
    """Deja la sesión en la cookie. También al aceptar una invitación (D44)."""
    # Sin max_age: la duración la controla el servidor (8 h sin uso, 7 días como mucho).
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", path="/",
                        secure=get_settings().cookie_secure)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, session: SessionDep, token: SessionTokenDep):
    """Cierra la sesión de este navegador; las de otros dispositivos siguen abiertas."""
    if token:
        auth.logout(session, token)
    _delete_session_cookie(response)


def _delete_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax", path="/",
                           secure=get_settings().cookie_secure)


@router.post("/account/delete", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(data: AccountDeletionIn, response: Response, user: CurrentUser,
                   session: SessionDep):
    """Borra la cuenta del usuario, pidiendo la contraseña (D62). 409 si es el único
    propietario de alguna empresa."""
    try:
        accounts.delete_account(session, user, password=data.password)
    except auth.WrongPassword as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    _delete_session_cookie(response)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    """El usuario de la sesión abierta."""
    return user


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChangeIn, user: CurrentUser, session: SessionDep,
                    token: SessionTokenDep):
    """Cambia la contraseña pidiendo la actual. Las demás sesiones del usuario se cierran."""
    try:
        auth.change_password(session, user, current=data.current_password,
                             new=data.new_password, keep=token)
    except auth.WrongPassword as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED, response_class=Response)
def forgot_password(data: PasswordForgotIn, tasks: BackgroundTasks, session: SessionDep,
                    mailer: MailerDep):
    """Envía un enlace para elegir otra contraseña (D60). Sin sesión.

    Responde lo mismo exista o no la cuenta. El trabajo se hace después de responder: el
    tiempo de la respuesta tampoco lo revela. Sin correo configurado, 503.
    """
    if mailer is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NO_MAIL)
    if not auth.is_shared_account(get_settings(), data.email):       # D66.
        tasks.add_task(_send_reset_link, session, mailer, auth.normalize_email(data.email))
    return Response(status_code=status.HTTP_202_ACCEPTED, background=tasks)


def _send_reset_link(session: Session, mailer: Mailer, email: str) -> None:
    token = password_reset.request(session, email)
    if token is None:
        return
    try:
        mailer.send(password_reset_mail(get_settings(), to=email, token=token))
    except MailError as exc:
        logger.error("No se pudo enviar el correo para restablecer una contraseña: %s", exc)


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(data: PasswordResetIn, session: SessionDep):
    """Pone la contraseña nueva con el enlace del correo, que deja de valer. Cierra todas
    las sesiones de la cuenta. Sin sesión: la protege el enlace, de un solo uso."""
    password_reset.reset(session, data.token, password=data.password)
