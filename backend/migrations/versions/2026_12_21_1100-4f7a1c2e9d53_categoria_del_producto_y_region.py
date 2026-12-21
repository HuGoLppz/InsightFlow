"""categoría del producto y región de cada línea de venta (D55 y D56)

Dos columnas opcionales, con el texto tal como venía en el archivo. Las líneas ya
importadas se quedan sin ellas: para tenerlas hay que revertir la carga y volver a
importar el archivo con un perfil que las lea. Añadirlas no reescribe la tabla, y los
totales precalculados no las usan.

Revision ID: 4f7a1c2e9d53
Revises: 8b90f164643d
Create Date: 2026-12-21 11:00:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4f7a1c2e9d53'
down_revision: Union[str, Sequence[str], None] = '8b90f164643d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('sales_lines', sa.Column('product_category', sa.Text(), nullable=True))
    op.add_column('sales_lines', sa.Column('region', sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('sales_lines', 'region')
    op.drop_column('sales_lines', 'product_category')
