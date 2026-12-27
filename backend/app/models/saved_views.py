"""Vistas guardadas: una pantalla con sus filtros, con un nombre (D103)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, CheckConstraint, ForeignKeyConstraint, Index, Text, false
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, text_enum, uuid_pk


class ViewScreen(StrEnum):
    """Las pantallas que se pueden guardar. La dirección la arma el frontend desde aquí."""
    PANEL = "panel"
    PRODUCTS = "products"
    COUNTRIES = "countries"
    ORIGINS = "origins"
    RETURNS = "returns"
    CUSTOMERS = "customers"
    SCHEDULE = "schedule"
    REPORT = "report"       # Un informe a medida (D99).


class SavedView(Base):
    """De un miembro de la empresa. Al salir de ella se borra con su pertenencia, también si
    estaba compartida."""
    __tablename__ = "saved_views"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID]
    user_id: Mapped[uuid.UUID]
    name: Mapped[str] = mapped_column(Text)
    screen: Mapped[ViewScreen] = mapped_column(text_enum(ViewScreen, "screen"))
    params: Mapped[dict[str, str]] = mapped_column(JSONB)
    shared: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(["company_id", "user_id"],
                             ["company_memberships.company_id", "company_memberships.user_id"],
                             ondelete="CASCADE"),
        CheckConstraint("char_length(name) BETWEEN 1 AND 60", name="name_length"),
        Index(None, "company_id", "user_id"),
    )
