"""Login, cierre de sesión y cambio de contraseña (Etapa 6, D33 y T33).

La sesión va en una cookie HttpOnly: el código de la página no puede leerla, y el
navegador no la envía en un POST que viene de otra web (SameSite=Lax).
"""

import logging

from cryptography.fernet import Fernet
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, CurrentUser, MailerDep, SessionDep, SessionTokenDep
from app.api.login_throttle import LoginThrottle, LoginThrottleDep, TooManySignups
from app import i18n
from app.core.config import get_settings
from app.i18n import N_, _
from app.models import User
from app.schemas.auth import (AccountDeletionIn, LanguageIn, LoginCodeIn, LoginIn, PasswordChangeIn,
                              PasswordForgotIn, PasswordResetIn, RecoveryCodesOut, SecondStepOut,
                              SignupConfirmIn, SignupIn, SignupStatusOut,
                              TwoFactorDisableIn, TwoFactorEnableIn, TwoFactorSetupIn,
                              TwoFactorSetupOut, UserOut)
from app.schemas.trial import TrialOut
from app.services import accounts, auth, password_reset, signup, totp, trial, two_factor
from app.services.mail import (Mailer, MailError, already_registered_mail, password_reset_mail,
                               signup_mail)

router = APIRouter(prefix="/auth", tags=["sesión"])
logger = logging.getLogger(__name__)

NO_MAIL = N_("Esta instalación no puede enviar correos. Pide al administrador de InsightFlow que "
             "te ponga otra contraseña.")
NO_TWO_FACTOR = N_("Esta instalación no ofrece la verificación en dos pasos. Pide al administrador de "
                   "InsightFlow que la prepare.")
SIGNUP_CLOSED = N_("El registro no está abierto en esta instalación: las cuentas las crea el "
                   "administrador de InsightFlow.")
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
    """El usuario con su periodo de prueba (D94) y el estado de su verificación en dos pasos,
    que está en otra tabla."""
    out = UserOut.model_validate(user)
    ends = trial.of(user.trial_ends_at)
    out.trial = TrialOut.model_validate(ends) if ends else None
    state = two_factor.status(session, user)
    out.two_factor_available = get_settings().two_factor_key is not None and not out.shared
    out.two_factor_enabled, out.recovery_codes_left = state.enabled, state.recovery_codes_left
    if out.shared:
        out.language = None         # Es de muchos: cada uno, el de su navegador (D119).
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


@router.put("/language", status_code=status.HTTP_204_NO_CONTENT)
def set_language(data: LanguageIn, user: CurrentUser, session: SessionDep):
    """El idioma de la persona (D119): el de sus pantallas, sus descargas y sus correos."""
    user.language = data.language
    session.commit()


def _cipher() -> Fernet:
    cipher = two_factor.cipher_from_settings(get_settings())
    if cipher is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, _(NO_TWO_FACTOR))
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
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, _(NO_MAIL))
    if not auth.is_shared_account(get_settings(), data.email):       # D66.
        tasks.add_task(_send_reset_link, session, mailer, auth.normalize_email(data.email))
    return Response(status_code=status.HTTP_202_ACCEPTED, background=tasks)


def _send_reset_link(session: Session, mailer: Mailer, email: str) -> None:
    token = password_reset.request(session, email)
    if token is None:
        return
    # En el de la cuenta; si aún no tiene, en el del navegador que lo pide (D119).
    i18n.adopt(auth.language_of(session, email))
    try:
        mailer.send(password_reset_mail(get_settings(), to=email, token=token))
    except MailError as exc:
        logger.error("No se pudo enviar el correo para restablecer una contraseña: %s", exc)


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(data: PasswordResetIn, session: SessionDep):
    """Pone la contraseña nueva con el enlace del correo, que deja de valer. Cierra todas
    las sesiones de la cuenta. Sin sesión: la protege el enlace, de un solo uso."""
    password_reset.reset(session, data.token, password=data.password)


# --- Registro abierto (D94) -------------------------------------------------------------

@router.get("/signup", response_model=SignupStatusOut)
def signup_status():
    """Si cualquiera puede crearse una cuenta. Sin sesión: lo pregunta la presentación."""
    return SignupStatusOut(open=get_settings().signup_enabled)


@router.post("/signup", status_code=status.HTTP_202_ACCEPTED, response_class=Response)
def sign_up(data: SignupIn, request: Request, tasks: BackgroundTasks, session: SessionDep,
            mailer: MailerDep):
    """Pide una cuenta: envía un enlace para confirmarla. Sin sesión. Con el registro cerrado, 403.

    Responde lo mismo tenga o no cuenta ese email, y trabaja después de responder: el tiempo
    tampoco lo revela. Si la tiene, se le dice por correo. Con demasiadas desde la misma
    dirección, 429.
    """
    _require_signup_open()
    if mailer is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, _(NO_MAIL))
    throttle: LoginThrottle = request.app.state.signup_throttle
    address = request.client.host if request.client else ""
    if not throttle.claim(address):
        raise TooManySignups(throttle.retry_after(address))
    if not auth.is_shared_account(get_settings(), data.email):       # D66.
        tasks.add_task(_send_signup_link, session, mailer, data)
    return Response(status_code=status.HTTP_202_ACCEPTED, background=tasks)


def _send_signup_link(session: Session, mailer: Mailer, data: SignupIn) -> None:
    asked = signup.request(session, email=data.email, display_name=data.display_name,
                           password=data.password)
    if asked is None:
        return
    i18n.adopt(auth.language_of(session, data.email))       # Solo si ya tenía cuenta.
    try:
        mailer.send(signup_mail(get_settings(), to=data.email, token=asked.token) if asked.token
                    else already_registered_mail(get_settings(), to=data.email))
    except MailError as exc:
        logger.error("No se pudo enviar el correo para confirmar una cuenta: %s", exc)


@router.post("/signup/confirm", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def confirm_signup(data: SignupConfirmIn, response: Response, session: SessionDep,
                   throttle: LoginThrottleDep):
    """Crea la cuenta con el enlace del correo y la contraseña que se eligió, y deja la sesión
    iniciada. Empieza la prueba de 30 días. Sin sesión: la protege el enlace, de un solo uso."""
    _require_signup_open()
    try:
        with throttle:
            result = signup.confirm(session, data.token, password=data.password)
    except auth.LoginFailed as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from None
    return logged_in(session, response, result)


def _require_signup_open() -> None:
    if not get_settings().signup_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, _(SIGNUP_CLOSED))
