"""Índice para detectar un archivo ya importado por su huella (D4).

Tarea 2.5. Ver docs/DATA_MODEL.md.

Revision ID: 18145a0c3b9f
Revises: 66bb2b4083cc
Create Date: 2026-12-16 20:52:10.800875+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '18145a0c3b9f'
down_revision: Union[str, Sequence[str], None] = '66bb2b4083cc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(op.f('ix_import_batches_company_id_source_sha256'), 'import_batches', ['company_id', 'source_sha256'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_import_batches_company_id_source_sha256'), table_name='import_batches')
