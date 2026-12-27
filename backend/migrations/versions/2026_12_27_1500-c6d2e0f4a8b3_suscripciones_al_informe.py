"""suscripciones al informe por correo (D90)

`report_subscriptions`: qué miembro recibe el informe de qué empresa, cada cuánto y hasta
qué día se le ha enviado. Se borra con su pertenencia. Con seguridad a nivel de fila, como
las demás tablas con datos de una empresa (4de2bbca2c71).

Revision ID: c6d2e0f4a8b3
Revises: b5c1d9e3f7a2
Create Date: 2026-12-27 15:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c6d2e0f4a8b3'
down_revision: Union[str, Sequence[str], None] = 'b5c1d9e3f7a2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'report_subscriptions',
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('frequency', sa.Enum('weekly', 'monthly', name='frequency', native_enum=False,
                                       create_constraint=True, length=7), nullable=False),
        sa.Column('token', sa.Text(), nullable=False),
        sa.Column('sent_through', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(
            ['company_id', 'user_id'], ['company_memberships.company_id', 'company_memberships.user_id'],
            name=op.f('fk_report_subscriptions_company_id_company_memberships'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('company_id', 'user_id', name=op.f('pk_report_subscriptions')),
        sa.UniqueConstraint('token', name=op.f('uq_report_subscriptions_token')),
    )
    op.execute("ALTER TABLE report_subscriptions ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON report_subscriptions TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('report_subscriptions')
