"""Registro de actividad: quién hizo qué y cuándo (D116). Solo se añade y se lee."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, uuid_pk


class ActivityLog(Base):
    __tablename__ = "activity_log"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    # Vacío si la cuenta se ha borrado: «usuario eliminado».
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # «tipo.lo_que_pasó» (services/activity.py). Sin CHECK: una acción nueva no pide migración.
    action: Mapped[str] = mapped_column(Text)
    # Sobre qué: el nombre de un archivo, un perfil, una persona de la empresa… Nunca
    # contraseñas, tokens ni datos de clientes.
    target: Mapped[str] = mapped_column(Text, default="", server_default="")
    # Un valor que traduce la pantalla: un rol, unas fechas, los ajustes cambiados.
    detail: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        Index(None, "company_id", "created_at", "id"),
        Index(None, "user_id"),
    )
