"""tienda, canal y vendedor de cada línea de venta (D80)

Tres columnas opcionales, con el texto tal como venía en el archivo. Las líneas ya
importadas se quedan sin ellas: para tenerlas hay que revertir la carga y volver a
importar el archivo con un perfil que las lea. Añadirlas no reescribe la tabla, y los
totales precalculados no las usan.

Revision ID: d41b8f6c2e97
Revises: a7c3d91e5b20
Create Date: 2026-12-27 10:00:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd41b8f6c2e97'
down_revision: Union[str, Sequence[str], None] = 'a7c3d91e5b20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = ('store', 'channel', 'seller')


def upgrade() -> None:
    """Upgrade schema."""
    for column in COLUMNS:
        op.add_column('sales_lines', sa.Column(column, sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    for column in reversed(COLUMNS):
        op.drop_column('sales_lines', column)
