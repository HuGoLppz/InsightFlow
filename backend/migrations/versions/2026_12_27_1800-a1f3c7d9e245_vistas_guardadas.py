"""vistas guardadas (D103)

`saved_views`: una pantalla con sus filtros, con nombre, de un miembro de una empresa. Se
borra con su pertenencia. Con seguridad a nivel de fila, como las demás tablas con datos de
una empresa (4de2bbca2c71).

Revision ID: a1f3c7d9e245
Revises: f2a9c6d4e1b7
Create Date: 2026-12-27 18:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'a1f3c7d9e245'
down_revision: Union[str, Sequence[str], None] = 'f2a9c6d4e1b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'saved_views',
        sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('screen', sa.Enum('panel', 'products', 'countries', 'origins', 'returns', 'customers',
                                    'schedule', name='screen', native_enum=False,
                                    create_constraint=True, length=9), nullable=False),
        sa.Column('params', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('shared', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('char_length(name) BETWEEN 1 AND 60', name=op.f('ck_saved_views_name_length')),
        sa.ForeignKeyConstraint(
            ['company_id', 'user_id'], ['company_memberships.company_id', 'company_memberships.user_id'],
            name=op.f('fk_saved_views_company_id_company_memberships'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_saved_views')),
    )
    op.create_index(op.f('ix_saved_views_company_id_user_id'), 'saved_views', ['company_id', 'user_id'])
    op.execute("ALTER TABLE saved_views ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON saved_views TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('saved_views')
