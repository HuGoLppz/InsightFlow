"""objetivos de ventas (D89)

`sales_targets`: el objetivo de ventas netas de cada mes y moneda. Con seguridad a nivel
de fila, como las demás tablas con datos de una empresa (4de2bbca2c71).

Revision ID: b5c1d9e3f7a2
Revises: 7e2a9d4c5b18
Create Date: 2026-12-27 14:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b5c1d9e3f7a2'
down_revision: Union[str, Sequence[str], None] = '7e2a9d4c5b18'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'sales_targets',
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('month', sa.Date(), nullable=False),
        sa.Column('currency', sa.Text(), nullable=False),
        sa.Column('amount', sa.Numeric(18, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('extract(day FROM month) = 1', name=op.f('ck_sales_targets_month_is_first_day')),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name=op.f('ck_sales_targets_currency_code')),
        sa.CheckConstraint('amount > 0', name=op.f('ck_sales_targets_amount_positive')),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_sales_targets_company_id_companies'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('company_id', 'month', 'currency', name=op.f('pk_sales_targets')),
    )
    op.execute("ALTER TABLE sales_targets ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON sales_targets TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('sales_targets')
