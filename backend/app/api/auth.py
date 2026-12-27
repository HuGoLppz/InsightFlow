"""Login, cierre de sesión y cambio de contraseña (Etapa 6, D33 y T33).

La sesión va en una cookie HttpOnly: el código de la página no puede leerla, y el
navegador no la envía en un POST que viene de otra web (SameSite=Lax).
"""

import logging

from cryptography.fernet import Fernet
from fastapi import APIRouter, BackgroundTasks, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, CurrentUser, MailerDep, SessionDep, SessionTokenDep
from app.api.login_throttle import LoginThrottleDep
from app.core.config import get_settings
from app.models import User
from app.schemas.auth import (AccountDeletionIn, LoginCodeIn, LoginIn, PasswordChangeIn,
                              PasswordForgotIn, PasswordResetIn, RecoveryCodesOut, SecondStepOut,
                              TwoFactorDisableIn, TwoFactorEnableIn, TwoFactorSetupIn,
                              TwoFactorSetupOut, UserOut)
from app.services import accounts, auth, password_reset, totp, two_factor
from app.services.mail import Mailer, MailError, password_reset_mail

router = APIRouter(prefix="/auth", tags=["sesión"])
logger = logging.getLogger(__name__)

NO_MAIL = ("Esta instalación no puede enviar correos. Pide al administrador de InsightFlow que "
           "te ponga otra contraseña.")
NO_TWO_FACTOR = ("Esta instalación no ofrece la verificación en dos pasos. Pide al administrador de "
                 "InsightFlow que la prepare.")
# Lo que responde un login correcto: la sesión abierta o, con la verificación en dos pasos, el
# resguardo para el segundo (D95).
LOGIN_RESPONSES = {200: {"model": UserOut}, 202: {"model": SecondStepOut}}


@router.post("/login", response_model=UserOut | SecondStepOut, responses=LOGIN_RESPONSES)
def login(data: LoginIn, response: Response, session: SessionDep, throttle: LoginThrottleDep):
    """Inicia sesión. Con email o contraseña incorrectos, o con la cuenta en espera
    tras 5 fallos, responde 401 siempre con el mismo mensaje. Con demasiados
    fallos desde la misma dirección, 429 (T40). Con la verificación en dos pasos activada,
    202 y sin sesión: falta POST /auth/login/code (D95)."""
    try:
        with throttle:
            # La contraseña de la cuenta compartida es pública: la espera tras 5 fallos solo
            # serviría para que cualquiera la cerrara a los demás (D66).
            result = auth.login(session, email=data.email, password=data.password,
                                lockout=not auth.is_shared_account(get_settings(), data.email))
    except auth.LoginFailed as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from None
    return logged_in(session, response, result)


@router.post("/login/code", response_model=UserOut)
def login_code(data: LoginCodeIn, response: Response, session: SessionDep, throttle: LoginThrottleDep):
    """El segundo paso: con el código de la aplicación, o uno de recuperación, abre la sesión.
    Un código equivocado, 401, y a los 5 hay que esperar; un primer paso caducado, 404."""
    try:
        with throttle:
            result = two_factor.finish_login(session, data.challenge, code=data.code,
                                             cipher=two_factor.cipher_from_settings(get_settings()))
    except auth.LoginFailed as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from None
    except two_factor.CannotCheckCodes as exc:
        logger.error("No se puede comprobar un código: falta TWO_FACTOR_KEY o no es la que cifró su secreto")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from None
    return logged_in(session, response, result)


def logged_in(session: Session, response: Response, result: auth.LoginResult) -> UserOut | SecondStepOut:
    """La respuesta a quien acierta la contraseña. También al aceptar una invitación (D44)."""
    if result.token is None:
        response.status_code = status.HTTP_202_ACCEPTED
        return SecondStepOut(challenge=result.challenge)
    set_session_cookie(response, result.token)
    return user_out(session, result.user)


def user_out(session: Session, user: User) -> UserOut:
    """El usuario con el estado de su verificación en dos pasos, que está en otra tabla."""
    out = UserOut.model_validate(user)
    state = two_factor.status(session, user)
    out.two_factor_available = get_settings().two_factor_key is not None and not out.shared
    out.two_factor_enabled, out.recovery_codes_left = state.enabled, state.recovery_codes_left
    return out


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
def me(user: CurrentUser, session: SessionDep):
    """El usuario de la sesión abierta."""
    return user_out(session, user)


def _cipher() -> Fernet:
    cipher = two_factor.cipher_from_settings(get_settings())
    if cipher is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NO_TWO_FACTOR)
    return cipher


@router.post("/two-factor/setup", response_model=TwoFactorSetupOut)
def setup_two_factor(data: TwoFactorSetupIn, response: Response, user: CurrentUser, session: SessionDep):
    """Empieza a activar la verificación en dos pasos, pidiendo la contraseña (D95): da el
    secreto para la aplicación del móvil. No cambia nada hasta POST /auth/two-factor/enable."""
    response.headers["Cache-Control"] = "no-store"
    try:
        setup = two_factor.begin(session, user, password=data.password, cipher=_cipher())
    except auth.WrongPassword as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    return TwoFactorSetupOut(qr=setup.qr, secret=totp.readable(setup.secret))


@router.post("/two-factor/enable", response_model=RecoveryCodesOut)
def enable_two_factor(data: TwoFactorEnableIn, response: Response, user: CurrentUser,
                      session: SessionDep, token: SessionTokenDep):
    """La activa con un primer código y da los de recuperación, solo esta vez. Las demás
    sesiones del usuario se cierran."""
    response.headers["Cache-Control"] = "no-store"
    try:
        codes = two_factor.enable(session, user, code=data.code, cipher=_cipher(), keep=token)
    except two_factor.WrongCode as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    except two_factor.CannotCheckCodes as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from None
    return RecoveryCodesOut(recovery_codes=codes)


@router.post("/two-factor/disable", status_code=status.HTTP_204_NO_CONTENT)
def disable_two_factor(data: TwoFactorDisableIn, user: CurrentUser, session: SessionDep):
    """La desactiva, pidiendo la contraseña."""
    try:
        two_factor.disable(session, user, password=data.password)
    except auth.WrongPassword as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None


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
