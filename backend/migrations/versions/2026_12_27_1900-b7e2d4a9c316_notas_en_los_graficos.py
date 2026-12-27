"""notas en los gráficos (D104)

`chart_notes`: un texto corto en un día o un periodo de una empresa. Si quien lo escribió
borra su cuenta, se queda sin nombre. Con seguridad a nivel de fila, como las demás tablas
con datos de una empresa (4de2bbca2c71).

Revision ID: b7e2d4a9c316
Revises: a1f3c7d9e245
Create Date: 2026-12-27 19:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b7e2d4a9c316'
down_revision: Union[str, Sequence[str], None] = 'a1f3c7d9e245'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'chart_notes',
        sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('author_id', sa.Uuid(), nullable=True),
        sa.Column('date_from', sa.Date(), nullable=False),
        sa.Column('date_to', sa.Date(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('char_length(text) BETWEEN 1 AND 150', name=op.f('ck_chart_notes_text_length')),
        sa.CheckConstraint('date_to >= date_from', name=op.f('ck_chart_notes_dates_in_order')),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'],
                                name=op.f('fk_chart_notes_company_id_companies'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['author_id'], ['users.id'],
                                name=op.f('fk_chart_notes_author_id_users'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_chart_notes')),
    )
    op.create_index(op.f('ix_chart_notes_company_id_date_from'), 'chart_notes', ['company_id', 'date_from'])
    op.execute("ALTER TABLE chart_notes ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON chart_notes TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('chart_notes')
