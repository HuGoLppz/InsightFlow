"""confirmar solas las cargas limpias (D137, D138)

En el perfil, si sus cargas se confirman solas. En la carga, si se confirmó así y, si el perfil
lo pide y aun así se ha quedado para revisar, por qué. Nadie lo tiene activado al migrar.

Revision ID: b2d9f4a7c130
Revises: f1b6c8d2a745
Create Date: 2027-01-01 10:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b2d9f4a7c130'
down_revision: Union[str, Sequence[str], None] = 'f1b6c8d2a745'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('import_profiles', sa.Column('auto_confirm', sa.Boolean(), nullable=False,
                                               server_default=sa.false()))
    op.add_column('import_batches', sa.Column('auto_confirmed', sa.Boolean(), nullable=False,
                                              server_default=sa.false()))
    op.add_column('import_batches', sa.Column('review_reason', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('import_batches', 'review_reason')
    op.drop_column('import_batches', 'auto_confirmed')
    op.drop_column('import_profiles', 'auto_confirm')
