"""objetivos por tienda y vendedor (D122)

`sales_targets` gana de quién es cada objetivo: `scope` (la empresa, una tienda o un vendedor)
y `place_key` (el texto agrupado de esa tienda o vendedor; vacío para la empresa). Los que ya
hay son de la empresa. La tabla conserva su seguridad a nivel de fila.

Volver atrás borra los objetivos de tiendas y vendedores: antes no se podían guardar.

Revision ID: a7d3e1f94c26
Revises: e4c2a7f95b18
Create Date: 2026-12-28 19:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a7d3e1f94c26'
down_revision: Union[str, Sequence[str], None] = 'e4c2a7f95b18'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

KEY = op.f('pk_sales_targets')
SCOPE = sa.Enum('company', 'store', 'seller', name='scope', native_enum=False)


def upgrade() -> None:
    op.add_column('sales_targets', sa.Column('scope', SCOPE, server_default='company', nullable=False))
    op.add_column('sales_targets', sa.Column('place_key', sa.Text(), server_default='', nullable=False))
    op.alter_column('sales_targets', 'scope', server_default=None)
    op.alter_column('sales_targets', 'place_key', server_default=None)
    op.create_check_constraint(op.f('ck_sales_targets_scope'), 'sales_targets',
                               "scope IN ('company', 'store', 'seller')")
    op.create_check_constraint(op.f('ck_sales_targets_place_of_scope'), 'sales_targets',
                               "(scope = 'company') = (place_key = '')")
    op.drop_constraint(KEY, 'sales_targets', type_='primary')
    op.create_primary_key(KEY, 'sales_targets', ['company_id', 'scope', 'place_key', 'month', 'currency'])


def downgrade() -> None:
    op.execute("DELETE FROM sales_targets WHERE scope <> 'company'")
    op.drop_constraint(KEY, 'sales_targets', type_='primary')
    op.create_primary_key(KEY, 'sales_targets', ['company_id', 'month', 'currency'])
    op.drop_constraint(op.f('ck_sales_targets_place_of_scope'), 'sales_targets', type_='check')
    op.drop_constraint(op.f('ck_sales_targets_scope'), 'sales_targets', type_='check')
    op.drop_column('sales_targets', 'place_key')
    op.drop_column('sales_targets', 'scope')
