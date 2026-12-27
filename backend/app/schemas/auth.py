"""Formato de login, sesión y contraseña en la API (D33)."""

import uuid

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.core.config import get_settings
from app.i18n import Language
from app.schemas.invitation import Email
from app.schemas.trial import TrialOut
from app.services.auth import MIN_PASSWORD_LENGTH, is_shared_account


class LoginIn(BaseModel):
    email: str
    password: str


class SecondStepOut(BaseModel):
    """La contraseña es correcta y falta el código: aún no hay sesión (D95)."""
    challenge: str      # Para POST /auth/login/code. Caduca a los 5 minutos.


class LoginCodeIn(BaseModel):
    challenge: str
    code: str           # El de la aplicación o uno de recuperación.


class TwoFactorSetupIn(BaseModel):
    password: str


class TwoFactorSetupOut(BaseModel):
    qr: str             # Imagen SVG, como dirección «data:».
    secret: str         # Lo mismo, para escribirlo a mano.


class TwoFactorEnableIn(BaseModel):
    code: str


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]       # Solo aparecen aquí: no se pueden volver a ver.


class TwoFactorDisableIn(BaseModel):
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    # Verificación en dos pasos (D95): si puede activarla, si la tiene y qué códigos le quedan.
    two_factor_available: bool = False
    two_factor_enabled: bool = False
    recovery_codes_left: int = 0
    trial: TrialOut | None = None       # D94. null: la cuenta no está en prueba y no caduca.
    language: Language | None = None    # D119. null: aún no se sabe, y vale el del navegador.

    @computed_field
    @property
    def shared(self) -> bool:
        """Si es la cuenta compartida de la demo, que solo puede consultar (D66)."""
        return is_shared_account(get_settings(), self.email)


class SignupStatusOut(BaseModel):
    open: bool


class SignupIn(BaseModel):
    email: Email
    display_name: str = Field(max_length=200)
    # Con máximo, a diferencia de las demás: aquí escribe cualquiera, sin cuenta ni invitación.
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=1024)


class SignupConfirmIn(BaseModel):
    token: str      # En el cuerpo, nunca en la ruta: así no queda en los registros.
    password: str


class AccountDeletionIn(BaseModel):
    password: str


class LanguageIn(BaseModel):
    language: Language


class PasswordForgotIn(BaseModel):
    email: str


class PasswordResetIn(BaseModel):
    token: str      # En el cuerpo, nunca en la ruta: así no queda en los registros.
    password: str = Field(min_length=MIN_PASSWORD_LENGTH)


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH)     # D58
