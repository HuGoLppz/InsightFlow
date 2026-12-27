"""claves para subir archivos desde otro programa (D93)

- `api_keys`: nombre, SHA-256 de la clave, perfil, quién la creó, último uso y revocación.
- `import_batches.uploaded_with_key`: el nombre de la clave con la que llegó una carga.

Revision ID: b5c81f2a9d63
Revises: 7e2a9d4c5b18
Create Date: 2026-12-27 15:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b5c81f2a9d63'
down_revision: Union[str, Sequence[str], None] = '7e2a9d4c5b18'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "nullif(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        'api_keys',
        sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('profile_id', sa.Uuid(), nullable=False),
        sa.Column('token_hash', sa.Text(), nullable=False),
        sa.Column('created_by', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('length(token_hash) = 64', name=op.f('ck_api_keys_token_hash_is_sha256')),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_api_keys_company_id_companies'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['profile_id', 'company_id'], ['import_profiles.id', 'import_profiles.company_id'], name=op.f('fk_api_keys_profile_id_company_id_import_profiles'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_api_keys_created_by_users'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_api_keys')),
        sa.UniqueConstraint('token_hash', name=op.f('uq_api_keys_token_hash')),
    )
    op.create_index(op.f('ix_api_keys_company_id'), 'api_keys', ['company_id'])
    op.execute("ALTER TABLE api_keys ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON api_keys TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")
    op.add_column('import_batches', sa.Column('uploaded_with_key', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('import_batches', 'uploaded_with_key')
    op.drop_table('api_keys')
