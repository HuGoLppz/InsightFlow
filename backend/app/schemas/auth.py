"""Formato de login, sesión y contraseña en la API (D33)."""

import uuid

from pydantic import BaseModel, ConfigDict, Field


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str


class PasswordChangeIn(BaseModel):
    current_password: str
    # D33: sin requisitos, salvo que no puede estar vacía.
    new_password: str = Field(min_length=1)
