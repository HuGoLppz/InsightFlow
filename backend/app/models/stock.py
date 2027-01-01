"""Existencias (D102): fotos de lo que hay en un día, aparte de las líneas de venta."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, ForeignKeyConstraint, Index, Integer, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, uuid_pk


class StockSnapshot(Base):
    """Una foto confirmada: de qué día es, de qué archivo salió y quién la subió."""
    __tablename__ = "stock_snapshots"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    # Si la persona borra su cuenta, la foto se queda sin nombre.
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    snapshot_date: Mapped[date] = mapped_column(Date)
    filename: Mapped[str] = mapped_column(Text)
    currency: Mapped[str] = mapped_column(Text)     # La del coste que traiga el archivo.
    # Cómo se leyó (columnas y formato), para proponerlo la próxima vez.
    reading: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = created_at()
    uploaded_with_key: Mapped[str | None] = mapped_column(Text)     # D140: el nombre de la clave.

    __table_args__ = (
        UniqueConstraint("company_id", "id"),
        Index(None, "company_id", "created_at"),
    )


class StockItem(Base):
    """Un producto de una foto, en una tienda si el archivo la trae."""
    __tablename__ = "stock_items"

    snapshot_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    # La tienda agrupada como en las ventas (D80); «none» sin ella.
    store_key: Mapped[str] = mapped_column(Text, primary_key=True)
    product_ref: Mapped[str] = mapped_column(Text, primary_key=True)
    company_id: Mapped[uuid.UUID]
    store: Mapped[str | None] = mapped_column(Text)
    product_name: Mapped[str | None] = mapped_column(Text)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 3))
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))

    __table_args__ = (
        ForeignKeyConstraint(["company_id", "snapshot_id"],
                             ["stock_snapshots.company_id", "stock_snapshots.id"],
                             ondelete="CASCADE"),
    )


class SupplierLeadTime(Base):
    """Cuántos días tarda en servir un proveedor (D143)."""
    __tablename__ = "supplier_lead_times"

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"),
                                                  primary_key=True)
    supplier_key: Mapped[str] = mapped_column(Text, primary_key=True)       # Como en los análisis (D105).
    days: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (CheckConstraint("days BETWEEN 1 AND 365", name="days_in_range"),)
