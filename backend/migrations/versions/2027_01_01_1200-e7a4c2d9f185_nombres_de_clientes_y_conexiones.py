"""nombres de clientes y conexiones con tiendas (D141, D142)

- `sales_lines.customer_name`: opcional. Las líneas ya importadas se quedan sin él.
- `shop_connections`: de qué tienda de internet se traen los pedidos, con su clave cifrada.
- `import_batches.connection_id`: la carga que llegó así. Con seguridad a nivel de fila.

Revision ID: e7a4c2d9f185
Revises: c5e1a8b3d742
Create Date: 2027-01-01 12:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e7a4c2d9f185'
down_revision: Union[str, Sequence[str], None] = 'c5e1a8b3d742'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.add_column('sales_lines', sa.Column('customer_name', sa.Text(), nullable=True))
    op.create_index(op.f('ix_sales_lines_customer_name'), 'sales_lines',
                    ['company_id', 'customer_ref', 'transaction_date'],
                    postgresql_where=sa.text('customer_name IS NOT NULL'))
    op.create_table(
        'shop_connections',
        sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('platform', sa.Text(), nullable=False),
        sa.Column('address', sa.Text(), nullable=False),
        sa.Column('credentials', sa.Text(), nullable=False),
        sa.Column('orders_since', sa.Date(), nullable=False),
        sa.Column('synced_until', sa.DateTime(timezone=True), nullable=True),
        sa.Column('next_run_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('last_ok_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('problem', sa.Text(), nullable=True),
        sa.Column('created_by', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("platform IN ('woocommerce', 'shopify')", name=op.f('ck_shop_connections_platform_known')),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'],
                                name=op.f('fk_shop_connections_company_id_companies'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'],
                                name=op.f('fk_shop_connections_created_by_users'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_shop_connections')),
        sa.UniqueConstraint('company_id', 'platform', 'address',
                            name=op.f('uq_shop_connections_company_id_platform_address')),
    )
    op.create_index(op.f('ix_shop_connections_next_run_at'), 'shop_connections', ['next_run_at'])
    op.execute("ALTER TABLE shop_connections ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON shop_connections TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")
    op.add_column('import_batches', sa.Column('connection_id', sa.Uuid(), nullable=True))
    op.create_foreign_key(op.f('fk_import_batches_connection_id_shop_connections'), 'import_batches',
                          'shop_connections', ['connection_id'], ['id'], ondelete='SET NULL')
    op.create_index(op.f('ix_import_batches_connection_id'), 'import_batches', ['connection_id'],
                    postgresql_where=sa.text('connection_id IS NOT NULL'))


def downgrade() -> None:
    op.drop_index(op.f('ix_import_batches_connection_id'), 'import_batches')
    op.drop_constraint(op.f('fk_import_batches_connection_id_shop_connections'), 'import_batches', type_='foreignkey')
    op.drop_column('import_batches', 'connection_id')
    op.drop_table('shop_connections')
    op.drop_index(op.f('ix_sales_lines_customer_name'), 'sales_lines')
    op.drop_column('sales_lines', 'customer_name')
