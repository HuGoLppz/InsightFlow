"""los analistas pueden importar, ajuste de la empresa (D47)

Una columna en companies: si los analistas de la empresa pueden importar con los
perfiles que ya hay (D48). Las empresas que ya existen empiezan sin el permiso, como
hasta ahora. No hace falta política nueva: companies ya tiene la suya.

Revision ID: 8b90f164643d
Revises: 31c5d39ad299
Create Date: 2026-12-20 21:13:24.866198+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8b90f164643d'
down_revision: Union[str, Sequence[str], None] = '31c5d39ad299'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('companies', sa.Column('analysts_can_import', sa.Boolean(),
                                         server_default=sa.text('false'), nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('companies', 'analysts_can_import')
