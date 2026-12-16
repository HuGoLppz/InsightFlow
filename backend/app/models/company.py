"""Empresas, usuarios y permisos (InsightFlow.md §5, decisión D14)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text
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
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
    )


class User(Base):
    """Usuario de la aplicación. Sin contraseña hasta que exista login (D14)."""
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(Text, unique=True)
    display_name: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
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
