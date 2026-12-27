"""Empresas, usuarios y permisos (InsightFlow.md §5, decisión D14)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, SmallInteger, Text,
                        UniqueConstraint, false)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, text_enum, uuid_pk

DEFAULT_TIMEZONE = "Europe/Madrid"


class Role(StrEnum):
    """Roles de InsightFlow.md §5."""
    OWNER = "owner"
    ADMIN = "admin"
    ANALYST = "analyst"
    READER = "reader"


class Company(Base):
    """Empresa o espacio de trabajo. Todos los datos de negocio cuelgan de una."""
    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(Text)
    # D24: los indicadores agrupan por día, semana y mes en esta zona. Nombre IANA,
    # validado en Python (ZoneInfo): PostgreSQL no puede comprobarlo en un CHECK.
    timezone: Mapped[str] = mapped_column(Text, default=DEFAULT_TIMEZONE,
                                          server_default=DEFAULT_TIMEZONE)
    # D47 y D48: si los analistas pueden importar con los perfiles que ya hay. Lo
    # cambia solo el propietario (D49).
    analysts_can_import: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # D114: el día en que empieza la semana (0 = lunes) y el mes en que empieza el año.
    week_start: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    year_start_month: Mapped[int] = mapped_column(SmallInteger, default=1, server_default="1")
    # D115: el sector con el que participa en la comparación. Vacío: no participa.
    benchmark_sector: Mapped[str | None] = mapped_column(Text)
    # D61: con fecha, la empresa está cerrada y a partir de entonces se borra.
    delete_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # D94: cuándo pasa a solo consulta. La hereda de quien la crea; vacío, no caduca.
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # D92: con ventas inventadas. No se importa en ella y se borra al momento.
    is_example: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
        CheckConstraint("week_start BETWEEN 0 AND 6", name="week_start_is_a_day"),
        CheckConstraint("year_start_month BETWEEN 1 AND 12", name="year_start_is_a_month"),
    )


class User(Base):
    """Usuario de la aplicación. Entra con su email y su contraseña (D33)."""
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(Text, unique=True)
    display_name: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()
    # Hash Argon2id (T33). Vacío: la cuenta no puede entrar hasta que se le dé una.
    password_hash: Mapped[str | None] = mapped_column(Text)
    # Intentos fallidos seguidos; al quinto, la cuenta espera 15 minutos (D33).
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # D94: fin de la prueba de una cuenta creada desde la web. Vacío: no caduca.
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # D119: el de sus pantallas y sus correos. Vacío hasta que entra o lo elige.
    language: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("language IN ('es', 'en', 'fr')", name="language_known"),
        # Se guarda normalizado: «Ana@x.com» y «ana@x.com» no pueden ser dos usuarios.
        CheckConstraint("email = lower(btrim(email)) AND position('@' in email) > 1",
                        name="email_normalized"),
    )


class CompanyMembership(Base):
    """Qué usuarios tienen acceso a qué empresa y con qué rol."""
    __tablename__ = "company_memberships"

    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[Role] = mapped_column(text_enum(Role, "role"))
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        # Para responder rápido a «¿a qué empresas tiene acceso este usuario?».
        Index(None, "user_id"),
    )


class UserSession(Base):
    """Una sesión iniciada (T33). Del token solo se guarda su SHA-256."""
    __tablename__ = "user_sessions"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = created_at()
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # Máximo: 7 días (D33).

    __table_args__ = (
        CheckConstraint("length(token_hash) = 64", name="token_hash_is_sha256"),
    )


class PasswordReset(Base):
    """Enlace para elegir otra contraseña (D60). Como mucho uno por cuenta, y solo su SHA-256."""
    __tablename__ = "password_resets"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # 1 hora (D60).

    __table_args__ = (
        CheckConstraint("length(token_hash) = 64", name="token_hash_is_sha256"),
    )


class Signup(Base):
    """Una cuenta pedida desde la web y sin confirmar (D94). Al confirmarla, se borra."""
    __tablename__ = "signups"

    email: Mapped[str] = mapped_column(Text, primary_key=True)
    display_name: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # 3 días.

    __table_args__ = (
        CheckConstraint("email = lower(btrim(email)) AND position('@' in email) > 1",
                        name="email_normalized"),
        CheckConstraint("length(token_hash) = 64", name="token_hash_is_sha256"),
    )


class TwoFactor(Base):
    """La verificación en dos pasos de un usuario (D95). Sin `enabled_at`, está a medio activar."""
    __tablename__ = "two_factor"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    # Cifrado con TWO_FACTOR_KEY (T54): hace falta entero para comprobar los códigos.
    secret: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()
    enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # El tramo de 30 segundos del último código usado: ni ese ni los anteriores valen otra vez.
    last_step: Mapped[int | None] = mapped_column(BigInteger)
    # La misma regla que con la contraseña (D33), en su propio recuento.
    failed_codes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RecoveryCode(Base):
    """Un código de recuperación sin usar (D95). Solo su SHA-256; al usarlo se borra."""
    __tablename__ = "recovery_codes"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    code_hash: Mapped[str] = mapped_column(Text, primary_key=True)

    __table_args__ = (
        CheckConstraint("length(code_hash) = 64", name="code_hash_is_sha256"),
    )


class LoginChallenge(Base):
    """Alguien ha acertado la contraseña y le falta el código (D95). Solo el SHA-256 de su token."""
    __tablename__ = "login_challenges"

    token_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # La invitación que se acepta al terminar. Si se revoca antes, hay que volver a empezar.
    invitation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("invitations.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # 5 minutos.

    __table_args__ = (
        CheckConstraint("length(token_hash) = 64", name="token_hash_is_sha256"),
    )


class Invitation(Base):
    """Invitación a una empresa con un enlace de un solo uso (D44).

    Del enlace solo se guarda su SHA-256, como de las sesiones. Al aceptarla, se borra.
    """
    __tablename__ = "invitations"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"))
    email: Mapped[str] = mapped_column(Text)
    role: Mapped[Role] = mapped_column(text_enum(Role, "role"))
    # Quién invitó. Si su cuenta se borra, la invitación sigue valiendo.
    invited_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"))
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # 7 días (D44).

    __table_args__ = (
        # Una por persona y empresa: invitar otra vez sustituye el enlace anterior.
        UniqueConstraint("company_id", "email"),
        CheckConstraint("email = lower(btrim(email)) AND position('@' in email) > 1",
                        name="email_normalized"),
        CheckConstraint("length(token_hash) = 64", name="token_hash_is_sha256"),
    )
