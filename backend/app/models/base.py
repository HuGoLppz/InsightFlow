"""Base común de los modelos SQLAlchemy."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, MetaData, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Nombres explícitos y estables para índices y restricciones: así las migraciones
# pueden referirse a ellos y los mensajes de error dicen qué regla se ha incumplido.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def uuid_pk() -> Mapped[uuid.UUID]:
    # PostgreSQL 18 genera UUID v7: ordenados por fecha de creación, lo que
    # mantiene compactos los índices, y sin revelar cuántos registros hay.
    return mapped_column(primary_key=True, server_default=text("uuidv7()"))


def created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def text_enum(enum_class: type[StrEnum], name: str) -> Enum:
    """Columna de texto restringida a los valores de un enum de Python.

    Se guarda como VARCHAR con una restricción CHECK, no como tipo ENUM nativo de
    PostgreSQL: ampliar un ENUM nativo es incómodo en las migraciones. El enum de
    Python es la única fuente de los valores permitidos.
    """
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        values_callable=lambda members: [member.value for member in members],
    )
