"""Claves para subir archivos desde otro programa (D93)."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, uuid_pk


class ApiKey(Base):
    """Una clave de una empresa: solo sube archivos: de ventas, con su perfil, o de existencias (D140)."""
    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="sales", server_default="sales")     # sales o stock.
    profile_id: Mapped[uuid.UUID | None]        # Solo en las de ventas.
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
        CheckConstraint("kind IN ('sales', 'stock')", name="kind_known"),
        CheckConstraint("(kind = 'sales') = (profile_id IS NOT NULL)", name="profile_of_kind"),
        CheckConstraint("length(token_hash) = 64", name="token_hash_is_sha256"),
        Index(None, "company_id"),
    )
