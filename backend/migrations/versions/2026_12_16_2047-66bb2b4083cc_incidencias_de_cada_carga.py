"""Incidencias de cada carga: errores, advertencias y notas.

Tarea 2.4. Ver docs/DATA_MODEL.md.

Revision ID: 66bb2b4083cc
Revises: 56d59407db06
Create Date: 2026-12-16 20:47:57.711138+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '66bb2b4083cc'
down_revision: Union[str, Sequence[str], None] = '56d59407db06'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('import_issues',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.Column('import_batch_id', sa.Uuid(), nullable=False),
    sa.Column('level', sa.Enum('error', 'warning', 'info', name='level', native_enum=False, create_constraint=True), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('message', sa.Text(), nullable=False),
    sa.Column('source_row_number', sa.Integer(), nullable=True),
    sa.Column('field', sa.Text(), nullable=True),
    sa.CheckConstraint('source_row_number >= 1', name=op.f('ck_import_issues_source_row_number_positive')),
    sa.ForeignKeyConstraint(['import_batch_id', 'company_id'], ['import_batches.id', 'import_batches.company_id'], name=op.f('fk_import_issues_import_batch_id_company_id_import_batches'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_import_issues'))
    )
    op.create_index(op.f('ix_import_issues_import_batch_id_source_row_number'), 'import_issues', ['import_batch_id', 'source_row_number'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_import_issues_import_batch_id_source_row_number'), table_name='import_issues')
    op.drop_table('import_issues')
