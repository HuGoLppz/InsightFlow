"""Objetivos de ventas (D89) y suscripciones al informe por correo (D90)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, Date, ForeignKey, ForeignKeyConstraint, Index, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, text_enum


class TargetScope(StrEnum):
    """De quién es un objetivo (D122). Menos la empresa, el valor es el de su `Dimension`."""
    COMPANY = "company"
    STORE = "store"
    SELLER = "seller"


class SalesTarget(Base):
    """Objetivo de ventas netas de un mes en una moneda (D89), de toda la empresa o de una de
    sus tiendas o vendedores (D122)."""
    __tablename__ = "sales_targets"

    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True)
    scope: Mapped[TargetScope] = mapped_column(text_enum(TargetScope, "scope"), primary_key=True,
                                               default=TargetScope.COMPANY)
    # Su texto agrupado (`places.text_key`); vacío, el de la empresa.
    place_key: Mapped[str] = mapped_column(Text, primary_key=True, default="")
    month: Mapped[date] = mapped_column(Date, primary_key=True)         # Su primer día.
    currency: Mapped[str] = mapped_column(Text, primary_key=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        CheckConstraint("extract(day FROM month) = 1", name="month_is_first_day"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_code"),
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("(scope = 'company') = (place_key = '')", name="place_of_scope"),
    )


class ReportFrequency(StrEnum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class ReportSubscription(Base):
    """Un miembro que recibe el informe de una empresa por correo (D90). Al salir de la
    empresa, se borra con su pertenencia."""
    __tablename__ = "report_subscriptions"

    company_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    frequency: Mapped[ReportFrequency] = mapped_column(text_enum(ReportFrequency, "frequency"))
    # Solo sirve para dejar de recibirlo. Va entero: hace falta en cada correo.
    token: Mapped[str] = mapped_column(Text, unique=True)
    sent_through: Mapped[date | None] = mapped_column(Date)    # Último día del último enviado.
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(["company_id", "user_id"],
                             ["company_memberships.company_id", "company_memberships.user_id"],
                             ondelete="CASCADE"),
    )


class ReportDownload(Base):
    """El Excel de un informe a medida que un miembro recibe por correo (D113). Al salir de la
    empresa o borrarse el informe, se borra con él."""
    __tablename__ = "report_downloads"

    view_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("saved_views.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    company_id: Mapped[uuid.UUID]
    frequency: Mapped[ReportFrequency] = mapped_column(text_enum(ReportFrequency, "frequency"))
    token: Mapped[str] = mapped_column(Text, unique=True)      # Para dejar de recibirlo.
    sent_through: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(["company_id", "user_id"],
                             ["company_memberships.company_id", "company_memberships.user_id"],
                             ondelete="CASCADE"),
        Index(None, "company_id", "user_id"),
    )
