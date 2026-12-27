"""claves para consultar las cifras desde un asistente de IA (D109)

`assistant_keys`: nombre, SHA-256 de la clave, si incluye clientes, quién la creó, último uso y
revocación. Con seguridad a nivel de fila, como las demás tablas de una empresa.

Revision ID: e4c8a2f7b913
Revises: c3f8b1d6a2e9
Create Date: 2026-12-28 15:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e4c8a2f7b913'
down_revision: Union[str, Sequence[str], None] = 'c3f8b1d6a2e9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'assistant_keys',
        sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('token_hash', sa.Text(), nullable=False),
        sa.Column('include_customers', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('created_by', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('length(token_hash) = 64', name=op.f('ck_assistant_keys_token_hash_is_sha256')),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_assistant_keys_company_id_companies'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_assistant_keys_created_by_users'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_assistant_keys')),
        sa.UniqueConstraint('token_hash', name=op.f('uq_assistant_keys_token_hash')),
    )
    op.create_index(op.f('ix_assistant_keys_company_id'), 'assistant_keys', ['company_id'])
    op.execute("ALTER TABLE assistant_keys ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON assistant_keys TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('assistant_keys')
