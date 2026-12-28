"""motivo del descuento (D123) y modelo, talla y color (D124)

Cuatro textos opcionales más en cada línea de venta. Las que ya hay quedan sin ellos: solo los
trae una carga nueva que los lea.

Revision ID: f1b6c8d2a745
Revises: a7d3e1f94c26
Create Date: 2026-12-28 20:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f1b6c8d2a745'
down_revision: Union[str, Sequence[str], None] = 'a7d3e1f94c26'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = ('discount_reason', 'product_model', 'product_size', 'product_color')


def upgrade() -> None:
    for column in COLUMNS:
        op.add_column('sales_lines', sa.Column(column, sa.Text(), nullable=True))


def downgrade() -> None:
    for column in reversed(COLUMNS):
        op.drop_column('sales_lines', column)
