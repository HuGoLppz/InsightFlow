"""existencias (D102)

`stock_snapshots` y `stock_items`: las fotos de existencias de una empresa, aparte de las líneas
de venta. Con seguridad a nivel de fila, como las demás tablas con datos de una empresa
(4de2bbca2c71).

Revision ID: d5a8c3f1e6b2
Revises: c9d4e1f8a270
Create Date: 2026-12-27 21:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'd5a8c3f1e6b2'
down_revision: Union[str, Sequence[str], None] = 'c9d4e1f8a270'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'stock_snapshots',
        sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('created_by', sa.Uuid(), nullable=True),
        sa.Column('snapshot_date', sa.Date(), nullable=False),
        sa.Column('filename', sa.Text(), nullable=False),
        sa.Column('currency', sa.Text(), nullable=False),
        sa.Column('reading', postgresql.JSONB(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'],
                                name=op.f('fk_stock_snapshots_company_id_companies'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'],
                                name=op.f('fk_stock_snapshots_created_by_users'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_stock_snapshots')),
        sa.UniqueConstraint('company_id', 'id', name=op.f('uq_stock_snapshots_company_id_id')),
    )
    op.create_index(op.f('ix_stock_snapshots_company_id_created_at'), 'stock_snapshots',
                    ['company_id', 'created_at'])
    op.create_table(
        'stock_items',
        sa.Column('snapshot_id', sa.Uuid(), nullable=False),
        sa.Column('store_key', sa.Text(), nullable=False),
        sa.Column('product_ref', sa.Text(), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('store', sa.Text(), nullable=True),
        sa.Column('product_name', sa.Text(), nullable=True),
        sa.Column('quantity', sa.Numeric(20, 3), nullable=False),
        sa.Column('unit_cost', sa.Numeric(18, 4), nullable=True),
        sa.ForeignKeyConstraint(['company_id', 'snapshot_id'],
                                ['stock_snapshots.company_id', 'stock_snapshots.id'],
                                name=op.f('fk_stock_items_company_id_stock_snapshots'),
                                ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('snapshot_id', 'store_key', 'product_ref', name=op.f('pk_stock_items')),
    )
    for table in ('stock_snapshots', 'stock_items'):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY company_isolation ON {table} TO {ROLE} "
                   f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('stock_items')
    op.drop_table('stock_snapshots')
