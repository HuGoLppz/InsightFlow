"""archivar perfiles de importación (D63)

`import_profiles.archived_at`: con fecha, el perfil no se ofrece al importar. Las cargas
que lo usaron siguen apuntando a él.

Revision ID: e83c51d0f6ba
Revises: b2d94e7a5f18
Create Date: 2026-12-22 11:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e83c51d0f6ba'
down_revision: Union[str, Sequence[str], None] = 'b2d94e7a5f18'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('import_profiles', sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('import_profiles', 'archived_at')
