"""claves para subir existencias (D140)

Una clave es de ventas, con su perfil, o de existencias, sin él. Las que ya hay son de ventas y
no ganan nada. Cada foto dice, si llegó así, con qué clave.

Revision ID: c5e1a8b3d742
Revises: b2d9f4a7c130
Create Date: 2027-01-01 11:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c5e1a8b3d742'
down_revision: Union[str, Sequence[str], None] = 'b2d9f4a7c130'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('api_keys', sa.Column('kind', sa.Text(), nullable=False, server_default='sales'))
    op.alter_column('api_keys', 'profile_id', existing_type=sa.Uuid(), nullable=True)
    op.create_check_constraint(op.f('ck_api_keys_kind_known'), 'api_keys', "kind IN ('sales', 'stock')")
    op.create_check_constraint(op.f('ck_api_keys_profile_of_kind'), 'api_keys',
                               "(kind = 'sales') = (profile_id IS NOT NULL)")
    op.add_column('stock_snapshots', sa.Column('uploaded_with_key', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('stock_snapshots', 'uploaded_with_key')
    op.execute("DELETE FROM api_keys WHERE kind = 'stock'")
    op.drop_constraint(op.f('ck_api_keys_profile_of_kind'), 'api_keys')
    op.drop_constraint(op.f('ck_api_keys_kind_known'), 'api_keys')
    op.alter_column('api_keys', 'profile_id', existing_type=sa.Uuid(), nullable=False)
    op.drop_column('api_keys', 'kind')
