"""resultados guardados de los análisis (D68)

`analysis_results`: la respuesta de un análisis, para no repetir el cálculo. Se puede
vaciar siempre. Como las demás tablas con datos de una empresa, tiene seguridad a nivel
de fila (4de2bbca2c71).

Revision ID: 9c2e7b41d8a5
Revises: e83c51d0f6ba
Create Date: 2026-12-22 18:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '9c2e7b41d8a5'
down_revision: Union[str, Sequence[str], None] = 'e83c51d0f6ba'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'analysis_results',
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('key', sa.Text(), nullable=False),
        sa.Column('fingerprint', sa.Text(), nullable=False),
        sa.Column('payload', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_analysis_results_company_id_companies'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('company_id', 'key', name=op.f('pk_analysis_results')),
    )
    op.create_index(op.f('ix_analysis_results_company_id_created_at'), 'analysis_results', ['company_id', 'created_at'])
    op.execute("ALTER TABLE analysis_results ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON analysis_results TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('analysis_results')
