"""Comparación con otras tiendas (D115): solo cifras de grupo, sin ninguna empresa.

Las escribe el trabajador una vez al mes; la aplicación solo las lee.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at


class BenchmarkRun(Base):
    """Un mes ya calculado. No se vuelve a calcular: comparar dos cálculos delataría a quien
    entró o salió."""
    __tablename__ = "benchmark_runs"

    month: Mapped[date] = mapped_column(Date, primary_key=True)
    computed_at: Mapped[datetime] = created_at()


class BenchmarkResult(Base):
    """Los cuartiles de una cifra en un sector, una moneda y un mes, ya redondeados."""
    __tablename__ = "benchmark_results"

    month: Mapped[date] = mapped_column(
        ForeignKey("benchmark_runs.month", ondelete="CASCADE"), primary_key=True)
    sector: Mapped[str] = mapped_column(Text, primary_key=True)
    currency: Mapped[str] = mapped_column(Text, primary_key=True)
    metric: Mapped[str] = mapped_column(Text, primary_key=True)
    p25: Mapped[Decimal] = mapped_column(Numeric)
    median: Mapped[Decimal] = mapped_column(Numeric)
    p75: Mapped[Decimal] = mapped_column(Numeric)
