"""plazos de los proveedores y avisos por correo (D143, D144)

Las dos tablas, con seguridad a nivel de fila.

Revision ID: f3b9d6a1e482
Revises: e7a4c2d9f185
Create Date: 2027-01-01 13:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f3b9d6a1e482'
down_revision: Union[str, Sequence[str], None] = 'e7a4c2d9f185'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"
TABLES = ('supplier_lead_times', 'alert_subscriptions')


def upgrade() -> None:
    op.create_table(
        'supplier_lead_times',
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('supplier_key', sa.Text(), nullable=False),
        sa.Column('days', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('days BETWEEN 1 AND 365', name=op.f('ck_supplier_lead_times_days_in_range')),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'],
                                name=op.f('fk_supplier_lead_times_company_id_companies'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('company_id', 'supplier_key', name=op.f('pk_supplier_lead_times')),
    )
    op.create_table(
        'alert_subscriptions',
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('token', sa.Text(), nullable=False),
        sa.Column('sent_through', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(
            ['company_id', 'user_id'], ['company_memberships.company_id', 'company_memberships.user_id'],
            name=op.f('fk_alert_subscriptions_company_id_company_memberships'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('company_id', 'user_id', name=op.f('pk_alert_subscriptions')),
        sa.UniqueConstraint('token', name=op.f('uq_alert_subscriptions_token')),
    )
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY company_isolation ON {table} TO {ROLE} "
                   f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
