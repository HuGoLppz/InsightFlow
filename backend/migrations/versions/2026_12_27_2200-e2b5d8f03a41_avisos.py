"""avisos (D111)

`alerts`: lo que merece atención en una empresa; `alert_reads`: quién lo ha visto;
`alert_checks`: cuándo miró el trabajador por última vez. Con seguridad a nivel de fila, como
las demás tablas con datos de una empresa (4de2bbca2c71).

Revision ID: e2b5d8f03a41
Revises: d1a4c7e92b30
Create Date: 2026-12-27 22:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'e2b5d8f03a41'
down_revision: Union[str, Sequence[str], None] = 'd1a4c7e92b30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def _now(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)


def _company_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(['company_id'], ['companies.id'],
                                   name=op.f(f'fk_{table}_company_id_companies'), ondelete='CASCADE')


def upgrade() -> None:
    op.create_table(
        'alerts',
        sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('currency', sa.Text(), server_default='', nullable=False),
        sa.Column('period', sa.Date(), nullable=False),
        sa.Column('data', postgresql.JSONB(), nullable=False),
        _now('created_at'),
        sa.Column('retired_at', sa.DateTime(timezone=True), nullable=True),
        _company_fk('alerts'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_alerts')),
        sa.UniqueConstraint('company_id', 'kind', 'currency', 'period',
                            name=op.f('uq_alerts_company_id_kind_currency_period')),
        sa.UniqueConstraint('id', 'company_id', name=op.f('uq_alerts_id_company_id')),
    )
    op.create_table(
        'alert_reads',
        sa.Column('alert_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        _now('created_at'),
        sa.ForeignKeyConstraint(['alert_id', 'company_id'], ['alerts.id', 'alerts.company_id'],
                                name=op.f('fk_alert_reads_alert_id_alerts'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'],
                                name=op.f('fk_alert_reads_user_id_users'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('alert_id', 'user_id', name=op.f('pk_alert_reads')),
    )
    op.create_index(op.f('ix_alert_reads_user_id'), 'alert_reads', ['user_id'])
    op.create_table(
        'alert_checks',
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('batches', sa.Text(), nullable=False),
        sa.Column('checked_on', sa.Date(), nullable=False),
        _company_fk('alert_checks'),
        sa.PrimaryKeyConstraint('company_id', name=op.f('pk_alert_checks')),
    )
    for table in ('alerts', 'alert_reads', 'alert_checks'):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY company_isolation ON {table} TO {ROLE} "
                   f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('alert_checks')
    op.drop_table('alert_reads')
    op.drop_table('alerts')
