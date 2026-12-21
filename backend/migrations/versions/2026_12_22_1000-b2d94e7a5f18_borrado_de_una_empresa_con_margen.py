"""borrado de una empresa con 7 días de margen (D61)

`companies.delete_after`: vacío, la empresa funciona con normalidad; con fecha, está
cerrada y a partir de entonces el trabajador la borra.

Revision ID: b2d94e7a5f18
Revises: 6a1f0c3b7d24
Create Date: 2026-12-22 10:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b2d94e7a5f18'
down_revision: Union[str, Sequence[str], None] = '6a1f0c3b7d24'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('companies', sa.Column('delete_after', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    # Ojo: una empresa pendiente de borrar volvería a estar abierta.
    op.drop_column('companies', 'delete_after')
