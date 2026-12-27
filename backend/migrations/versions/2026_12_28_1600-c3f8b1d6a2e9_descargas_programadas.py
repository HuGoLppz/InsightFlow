"""descargas programadas (D113)

`report_downloads`: qué miembro recibe por correo el Excel de qué informe y cada cuánto. Se
borra con el informe y con su pertenencia. Con seguridad a nivel de fila.

Revision ID: c3f8b1d6a2e9
Revises: b7e2a9c4f1d8
Create Date: 2026-12-28 14:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3f8b1d6a2e9'
down_revision: Union[str, Sequence[str], None] = 'b7e2a9c4f1d8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'report_downloads',
        sa.Column('view_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('frequency', sa.Enum('weekly', 'monthly', name='frequency', native_enum=False,
                                       create_constraint=True, length=7), nullable=False),
        sa.Column('token', sa.Text(), nullable=False),
        sa.Column('sent_through', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['view_id'], ['saved_views.id'],
                                name=op.f('fk_report_downloads_view_id_saved_views'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(
            ['company_id', 'user_id'], ['company_memberships.company_id', 'company_memberships.user_id'],
            name=op.f('fk_report_downloads_company_id_company_memberships'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('view_id', 'user_id', name=op.f('pk_report_downloads')),
        sa.UniqueConstraint('token', name=op.f('uq_report_downloads_token')),
    )
    op.create_index(op.f('ix_report_downloads_company_id_user_id'), 'report_downloads',
                    ['company_id', 'user_id'])
    op.execute("ALTER TABLE report_downloads ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON report_downloads TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('report_downloads')
