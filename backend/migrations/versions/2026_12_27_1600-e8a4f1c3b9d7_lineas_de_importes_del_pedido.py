"""líneas de los importes del pedido entero (D97)

`sales_lines.row_part`: una fila del archivo puede dar, además de su línea, el descuento, el
envío y el reembolso de su pedido. La fila deja de ser única por carga: lo es la fila y su parte.

Volver atrás borra esas líneas de más: sin `row_part` no caben. Hay que repetir esas cargas.

Revision ID: e8a4f1c3b9d7
Revises: b5c81f2a9d63
Create Date: 2026-12-27 16:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e8a4f1c3b9d7'
down_revision: Union[str, Sequence[str], None] = 'b5c81f2a9d63'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('sales_lines', sa.Column('row_part', sa.SmallInteger(),
                                           server_default=sa.text('0'), nullable=False))
    op.drop_constraint('uq_sales_lines_import_batch_id_source_row_number', 'sales_lines',
                       type_='unique')
    op.create_unique_constraint('uq_sales_lines_import_batch_id_source_row_number_row_part',
                                'sales_lines',
                                ['import_batch_id', 'source_row_number', 'row_part'])


def downgrade() -> None:
    op.execute('DELETE FROM sales_lines WHERE row_part > 0')
    op.drop_constraint('uq_sales_lines_import_batch_id_source_row_number_row_part', 'sales_lines',
                       type_='unique')
    op.create_unique_constraint('uq_sales_lines_import_batch_id_source_row_number', 'sales_lines',
                                ['import_batch_id', 'source_row_number'])
    op.drop_column('sales_lines', 'row_part')
