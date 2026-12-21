"""enlaces para restablecer la contraseña (D60)

`password_resets` guarda como mucho un enlace por cuenta: su SHA-256, nunca el enlace,
y su caducidad. No tiene datos de ninguna empresa y solo se usa sin sesión, así que el
rol de las peticiones de una empresa no puede leerla ni escribirla.

Revision ID: 6a1f0c3b7d24
Revises: 4f7a1c2e9d53
Create Date: 2026-12-22 09:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '6a1f0c3b7d24'
down_revision: Union[str, Sequence[str], None] = '4f7a1c2e9d53'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"


def upgrade() -> None:
    op.create_table(
        'password_resets',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('token_hash', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('length(token_hash) = 64', name=op.f('ck_password_resets_token_hash_is_sha256')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_password_resets_user_id_users'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', name=op.f('pk_password_resets')),
        sa.UniqueConstraint('token_hash', name=op.f('uq_password_resets_token_hash')),
    )
    # Los permisos por defecto (4de2bbca2c71) se lo darían todo.
    op.execute(f"REVOKE ALL ON password_resets FROM {ROLE}")


def downgrade() -> None:
    op.drop_table('password_resets')
