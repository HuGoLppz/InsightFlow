"""registro de actividad (D116)

`activity_log`: quién hizo qué en una empresa y cuándo. La aplicación solo puede añadir y
leer: se le quitan UPDATE, DELETE y TRUNCATE. El trabajador, con el rol propietario, borra lo
de más de 12 meses. Con seguridad a nivel de fila, como las demás tablas con datos de una
empresa (4de2bbca2c71).

Revision ID: c9d4e1f8a270
Revises: b7e2d4a9c316
Create Date: 2026-12-27 20:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c9d4e1f8a270'
down_revision: Union[str, Sequence[str], None] = 'b7e2d4a9c316'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'activity_log',
        sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=True),
        sa.Column('action', sa.Text(), nullable=False),
        sa.Column('target', sa.Text(), server_default='', nullable=False),
        sa.Column('detail', sa.Text(), server_default='', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'],
                                name=op.f('fk_activity_log_company_id_companies'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'],
                                name=op.f('fk_activity_log_user_id_users'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_activity_log')),
    )
    op.create_index(op.f('ix_activity_log_company_id_created_at_id'), 'activity_log',
                    ['company_id', 'created_at', 'id'])
    op.create_index(op.f('ix_activity_log_user_id'), 'activity_log', ['user_id'])
    op.execute("ALTER TABLE activity_log ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON activity_log TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")
    op.execute(f"REVOKE UPDATE, DELETE, TRUNCATE ON activity_log FROM {ROLE}")


def downgrade() -> None:
    op.drop_table('activity_log')
