"""Claves para consultar las cifras de una empresa desde un asistente de IA (D109)."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, uuid_pk


class AssistantKey(Base):
    """Una clave de una empresa: solo lee, y solo por /mcp. No es una clave de subida (D93)."""
    __tablename__ = "assistant_keys"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    # Solo el SHA-256: la clave se enseña una vez, al crearla.
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    # Sin ello, ninguna respuesta lleva códigos de cliente ni números de pedido.
    include_customers: Mapped[bool] = mapped_column(server_default=text("false"))
    # La clave vale mientras esta persona sea propietaria de la empresa.
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("length(token_hash) = 64", name="token_hash_is_sha256"),
        Index(None, "company_id"),
    )
