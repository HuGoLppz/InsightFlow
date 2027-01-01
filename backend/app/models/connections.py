"""Conexiones con tiendas de internet (D141)."""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, uuid_pk


class ShopConnection(Base):
    """De qué tienda se traen los pedidos, con qué clave y hasta cuándo se han traído."""
    __tablename__ = "shop_connections"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    platform: Mapped[str] = mapped_column(Text)         # woocommerce o shopify.
    address: Mapped[str] = mapped_column(Text)
    credentials: Mapped[str] = mapped_column(Text)      # Cifradas con CONNECTIONS_KEY. Nunca salen.
    orders_since: Mapped[date] = mapped_column(Date)    # Los pedidos anteriores no se traen.
    # Último cambio de pedido ya traído; vacío para traerlo todo desde `orders_since`.
    synced_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_ok_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    problem: Mapped[str | None] = mapped_column(Text)   # Por qué falló la última vez (Problem).
    # Las cargas entran en su nombre: sin permiso para importar, la conexión se para.
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        UniqueConstraint("company_id", "platform", "address"),
        CheckConstraint("platform IN ('woocommerce', 'shopify')", name="platform_known"),
        Index(None, "next_run_at"),
    )
