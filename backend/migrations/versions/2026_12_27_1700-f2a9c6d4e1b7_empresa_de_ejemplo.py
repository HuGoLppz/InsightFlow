"""empresa de ejemplo (D92)

`companies.is_example`: la empresa tiene ventas inventadas. En ella no se importa y su
propietario la borra al momento. Las que ya había no lo son.

Revision ID: f2a9c6d4e1b7
Revises: e8a4f1c3b9d7
Create Date: 2026-12-27 17:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f2a9c6d4e1b7'
down_revision: Union[str, Sequence[str], None] = 'e8a4f1c3b9d7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('companies', sa.Column('is_example', sa.Boolean(), nullable=False,
                                         server_default=sa.false()))


def downgrade() -> None:
    op.drop_column('companies', 'is_example')
