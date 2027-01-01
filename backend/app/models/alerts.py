"""Avisos de una empresa y quién los ha leído (D111)."""

import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, uuid_pk


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)                 # sales_drop, returns_up o no_data.
    currency: Mapped[str] = mapped_column(Text, default="", server_default="")    # Vacía en no_data.
    # El primer día del mes comparado o, en no_data, el último día con ventas.
    period: Mapped[date] = mapped_column(Date)
    # Las cifras con las que se escribe el aviso, los importes como texto. Sin datos de clientes.
    data: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = created_at()
    # La situación ya no se da (otra carga o una reversión). No se borra: si vuelve, es el mismo.
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("company_id", "kind", "currency", "period"),
        UniqueConstraint("id", "company_id"),
    )


class AlertRead(Base):
    """Un aviso que una persona ya ha visto."""
    __tablename__ = "alert_reads"

    alert_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    company_id: Mapped[uuid.UUID]
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(["alert_id", "company_id"], ["alerts.id", "alerts.company_id"],
                             ondelete="CASCADE"),
        Index(None, "user_id"),
    )


class AlertCheck(Base):
    """Con qué cargas y qué día miró el trabajador los avisos de una empresa por última vez."""
    __tablename__ = "alert_checks"

    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True)
    batches: Mapped[str] = mapped_column(Text)
    checked_on: Mapped[date] = mapped_column(Date)


class AlertSubscription(Base):
    """Un miembro que recibe por correo los avisos nuevos de una empresa (D144). Al salir de la
    empresa, se borra con su pertenencia."""
    __tablename__ = "alert_subscriptions"

    company_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(Text, unique=True)       # Solo sirve para dejar de recibirlos.
    # Los avisos hasta este momento ya se han enviado, o son de antes de apuntarse.
    sent_through: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(["company_id", "user_id"],
                             ["company_memberships.company_id", "company_memberships.user_id"],
                             ondelete="CASCADE"),
    )
