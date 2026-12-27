"""Claves para subir archivos desde otro programa (D93)."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, uuid_pk


class ApiKey(Base):
    """Una clave de una empresa: solo sube archivos, y solo con su perfil."""
    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    profile_id: Mapped[uuid.UUID]
    # Solo el SHA-256: la clave se enseña una vez, al crearla.
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    # La clave vale mientras esta persona pueda gestionar la empresa; sin ella, deja de valer.
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        # El perfil es de la misma empresa. Un perfil sin cargas se puede borrar: su clave
        # ya no serviría para nada y se va con él.
        ForeignKeyConstraint(["profile_id", "company_id"],
                             ["import_profiles.id", "import_profiles.company_id"],
                             ondelete="CASCADE"),
        CheckConstraint("length(token_hash) = 64", name="token_hash_is_sha256"),
        Index(None, "company_id"),
    )
