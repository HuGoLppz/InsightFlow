"""Clientes y productos repetidos (D118), y las líneas de venta tal como las leen los análisis."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, created_at, text_enum, uuid_pk
from .imports import ImportedLine


class CodeKind(StrEnum):
    CUSTOMER = "customer"
    PRODUCT = "product"


class MergedCode(Base):
    """Un código que cuenta como otro. No cambia ninguna línea: se aplica al leerlas.

    `main_code` es siempre el principal del grupo, que nunca está unido a otro: no hay cadenas
    ni ciclos (services/merges.py). `joined_to` es con cuál se unió: al separar un código,
    dice cuáles se van con él.
    """
    __tablename__ = "merged_codes"

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    kind: Mapped[CodeKind] = mapped_column(text_enum(CodeKind, "kind"))
    code: Mapped[str] = mapped_column(Text)
    main_code: Mapped[str] = mapped_column(Text)
    joined_to: Mapped[str] = mapped_column(Text)
    # Vacío si la persona borra su cuenta.
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        # Un código, en un solo grupo. Además permite a PostgreSQL no cruzar esta tabla cuando
        # un análisis no mira ni clientes ni productos.
        UniqueConstraint("company_id", "kind", "code"),
        CheckConstraint("code <> main_code AND code <> joined_to", name="not_itself"),
        Index(None, "company_id", "kind", "main_code"),
        Index(None, "created_by"),
    )


class DismissedMatch(Base):
    """Dos códigos que se parecen y no son lo mismo: no se vuelven a sugerir."""
    __tablename__ = "dismissed_matches"

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"),
                                                  primary_key=True)
    kind: Mapped[CodeKind] = mapped_column(text_enum(CodeKind, "kind"), primary_key=True)
    # Siempre en el mismo orden, para que la pareja no esté dos veces.
    code_a: Mapped[str] = mapped_column(Text, primary_key=True)
    code_b: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (CheckConstraint('code_a < code_b COLLATE "C"', name="codes_in_order"),)


def _lines():
    """Las líneas importadas, con los códigos unidos ya cambiados por el principal.

    Los originales quedan en `original_customer_ref` y `original_product_ref`. PostgreSQL
    integra esta subconsulta en la que la usa: conserva los índices de `sales_lines`, y si no
    se piden los códigos ni siquiera cruza la tabla de uniones.
    """
    line = ImportedLine.__table__
    customer = MergedCode.__table__.alias("merged_customer")
    product = MergedCode.__table__.alias("merged_product")

    def same(merged, kind: CodeKind, column):
        return ((merged.c.company_id == line.c.company_id) & (merged.c.kind == kind)
                & (merged.c.code == column))

    replaced = {"customer_ref": customer, "product_ref": product}
    columns = [func.coalesce(replaced[c.name].c.main_code, c).label(c.name) if c.name in replaced else c
               for c in line.c]
    return (select(*columns, line.c.customer_ref.label("original_customer_ref"),
                   line.c.product_ref.label("original_product_ref"))
            .select_from(line
                         .outerjoin(customer, same(customer, CodeKind.CUSTOMER, line.c.customer_ref))
                         .outerjoin(product, same(product, CodeKind.PRODUCT, line.c.product_ref)))
            .subquery("lines"))


class SalesLine(Base):
    """Una línea de venta para los análisis: la importada, con las uniones de D118 aplicadas.

    Es el único punto por el que pasan los análisis, así que ninguno puede olvidarlas. Solo se
    lee: para escribir, borrar o ver lo que traía el archivo está ImportedLine.
    """
    __table__ = _lines()
    __mapper_args__ = {"primary_key": [__table__.c.id]}
