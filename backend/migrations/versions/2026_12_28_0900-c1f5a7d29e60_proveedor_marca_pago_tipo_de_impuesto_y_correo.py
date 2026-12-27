"""proveedor, marca, forma de pago, tipo de impuesto y correo de cada línea (D101, D105 a D107)

Cinco columnas opcionales. Las líneas ya importadas se quedan sin ellas: para tenerlas hay
que revertir la carga y volver a importar el archivo con un perfil que las lea. Añadirlas no
reescribe la tabla, y los totales precalculados no las usan. La comprobación del tipo solo
recorre la tabla una vez, al crearla.

Revision ID: c1f5a7d29e60
Revises: f2a9c6d4e1b7
Create Date: 2026-12-28 09:00:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c1f5a7d29e60'
down_revision: Union[str, Sequence[str], None] = 'f2a9c6d4e1b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TEXTS = ('supplier', 'brand', 'payment_method', 'customer_email')


def upgrade() -> None:
    """Upgrade schema."""
    for column in TEXTS:
        op.add_column('sales_lines', sa.Column(column, sa.Text(), nullable=True))
    op.add_column('sales_lines', sa.Column('tax_rate', sa.Numeric(7, 4), nullable=True))
    op.create_check_constraint(op.f('ck_sales_lines_tax_rate_percentage'), 'sales_lines',
                               'tax_rate >= 0 AND tax_rate <= 100')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f('ck_sales_lines_tax_rate_percentage'), 'sales_lines', type_='check')
    op.drop_column('sales_lines', 'tax_rate')
    for column in reversed(TEXTS):
        op.drop_column('sales_lines', column)
