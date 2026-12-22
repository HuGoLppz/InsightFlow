"""Resultados guardados de los análisis (D68)."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class AnalysisResult(Base):
    """La respuesta de un análisis, para no repetir el cálculo.

    Se puede borrar siempre: se vuelve a calcular. Vale mientras coincida la huella de
    los datos y del código (app/services/saved_results.py).
    """
    __tablename__ = "analysis_results"

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"),
                                                  primary_key=True)
    # SHA-256 de la petición: los parámetros pueden llevar datos del cliente.
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(Text)
    payload: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 server_default=func.now())

    __table_args__ = (Index(None, "company_id", "created_at"),)
