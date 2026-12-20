"""Login, cierre de sesión y cambio de contraseña (Etapa 6, D33 y T33).

La sesión va en una cookie HttpOnly: el código de la página no puede leerla, y el
navegador no la envía en un POST que viene de otra web (SameSite=Lax).
"""

from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import SESSION_COOKIE, CurrentUser, SessionDep, SessionTokenDep
from app.core.config import get_settings
from app.schemas.auth import LoginIn, PasswordChangeIn, UserOut
from app.services import auth

router = APIRouter(prefix="/auth", tags=["sesión"])


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, response: Response, session: SessionDep):
    """Inicia sesión. Con email o contraseña incorrectos, o con la cuenta en espera
    tras 5 fallos, responde 401 siempre con el mismo mensaje."""
    try:
        result = auth.login(session, email=data.email, password=data.password)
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
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax", path="/",
                           secure=get_settings().cookie_secure)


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
