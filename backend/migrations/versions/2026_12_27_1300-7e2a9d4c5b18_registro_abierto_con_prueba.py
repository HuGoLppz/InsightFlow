"""registro abierto con periodo de prueba (D94)

- `signups`: las cuentas pedidas desde la web que aún no se han confirmado. No tiene datos de
  ninguna empresa, y el rol de las peticiones de una empresa no puede leerla ni escribirla.
- `users.trial_ends_at` y `companies.trial_ends_at`: cuándo acaba la prueba. Vacío, nunca: así
  quedan todas las cuentas y empresas que ya había.

Revision ID: 7e2a9d4c5b18
Revises: 3d8f1b6c0a52
Create Date: 2026-12-27 13:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7e2a9d4c5b18'
down_revision: Union[str, Sequence[str], None] = '3d8f1b6c0a52'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"


def upgrade() -> None:
    op.create_table(
        'signups',
        sa.Column('email', sa.Text(), nullable=False),
        sa.Column('display_name', sa.Text(), nullable=False),
        sa.Column('password_hash', sa.Text(), nullable=False),
        sa.Column('token_hash', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("email = lower(btrim(email)) AND position('@' in email) > 1", name=op.f('ck_signups_email_normalized')),
        sa.CheckConstraint('length(token_hash) = 64', name=op.f('ck_signups_token_hash_is_sha256')),
        sa.PrimaryKeyConstraint('email', name=op.f('pk_signups')),
        sa.UniqueConstraint('token_hash', name=op.f('uq_signups_token_hash')),
    )
    # Los permisos por defecto (4de2bbca2c71) se lo darían todo.
    op.execute(f"REVOKE ALL ON signups FROM {ROLE}")
    op.add_column('users', sa.Column('trial_ends_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('companies', sa.Column('trial_ends_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('companies', 'trial_ends_at')
    op.drop_column('users', 'trial_ends_at')
    op.drop_table('signups')
