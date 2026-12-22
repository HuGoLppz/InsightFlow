"""Formato de login, sesión y contraseña en la API (D33)."""

import uuid

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.core.config import get_settings
from app.services.auth import MIN_PASSWORD_LENGTH, is_shared_account


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str

    @computed_field
    @property
    def shared(self) -> bool:
        """Si es la cuenta compartida de la demo, que solo puede consultar (D66)."""
        return is_shared_account(get_settings(), self.email)


class AccountDeletionIn(BaseModel):
    password: str


class PasswordForgotIn(BaseModel):
    email: str


class PasswordResetIn(BaseModel):
    token: str      # En el cuerpo, nunca en la ruta: así no queda en los registros.
    password: str = Field(min_length=MIN_PASSWORD_LENGTH)


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH)     # D58
