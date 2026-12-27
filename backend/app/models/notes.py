"""Notas en los gráficos: un texto en un día o un periodo (D104)."""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, uuid_pk


class ChartNote(Base):
    __tablename__ = "chart_notes"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    # Si la persona borra su cuenta, la nota se queda sin nombre.
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    date_from: Mapped[date] = mapped_column(Date)
    date_to: Mapped[date] = mapped_column(Date)     # El mismo día si es de un solo día.
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        CheckConstraint("char_length(text) BETWEEN 1 AND 150", name="text_length"),
        CheckConstraint("date_to >= date_from", name="dates_in_order"),
        Index(None, "company_id", "date_from"),
    )
