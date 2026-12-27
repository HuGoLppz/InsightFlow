"""verificación en dos pasos (D95)

- `two_factor`: el secreto de cada usuario que la usa, cifrado con TWO_FACTOR_KEY, y el
  último código gastado.
- `recovery_codes`: el SHA-256 de los códigos de recuperación sin usar.
- `login_challenges`: quien ha acertado la contraseña y aún no ha dado el código.

Ninguna tiene datos de una empresa y solo se usan antes de entrar en una, así que el rol de
las peticiones de una empresa no puede leerlas ni escribirlas.

Revision ID: 3d8f1b6c0a52
Revises: 9c2e7b41d8a5
Create Date: 2026-12-27 12:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '3d8f1b6c0a52'
down_revision: Union[str, Sequence[str], None] = '9c2e7b41d8a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
TABLES = ("two_factor", "recovery_codes", "login_challenges")


def upgrade() -> None:
    op.create_table(
        'two_factor',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('secret', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('enabled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_step', sa.BigInteger(), nullable=True),
        sa.Column('failed_codes', sa.Integer(), server_default='0', nullable=False),
        sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_two_factor_user_id_users'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', name=op.f('pk_two_factor')),
    )
    op.create_table(
        'recovery_codes',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('code_hash', sa.Text(), nullable=False),
        sa.CheckConstraint('length(code_hash) = 64', name=op.f('ck_recovery_codes_code_hash_is_sha256')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_recovery_codes_user_id_users'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'code_hash', name=op.f('pk_recovery_codes')),
    )
    op.create_table(
        'login_challenges',
        sa.Column('token_hash', sa.Text(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('invitation_id', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('length(token_hash) = 64', name=op.f('ck_login_challenges_token_hash_is_sha256')),
        sa.ForeignKeyConstraint(['invitation_id'], ['invitations.id'], name=op.f('fk_login_challenges_invitation_id_invitations'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_login_challenges_user_id_users'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('token_hash', name=op.f('pk_login_challenges')),
    )
    op.create_index(op.f('ix_login_challenges_user_id'), 'login_challenges', ['user_id'])
    op.create_index(op.f('ix_login_challenges_invitation_id'), 'login_challenges', ['invitation_id'])
    # Los permisos por defecto (4de2bbca2c71) se lo darían todo.
    for table in TABLES:
        op.execute(f"REVOKE ALL ON {table} FROM {ROLE}")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
