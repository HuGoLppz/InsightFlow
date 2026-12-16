"""Esquema inicial: empresas, usuarios, permisos, perfiles, cargas y líneas de venta.

Tarea 2.2. Ver docs/DATA_MODEL.md.

Revision ID: 56d59407db06
Revises: 
Create Date: 2026-12-16 20:03:27.811416+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '56d59407db06'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('companies',
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("btrim(name) <> ''", name=op.f('ck_companies_name_not_blank')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_companies'))
    )
    op.create_table('users',
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('email', sa.Text(), nullable=False),
    sa.Column('display_name', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("email = lower(btrim(email)) AND position('@' in email) > 1", name=op.f('ck_users_email_normalized')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('email', name=op.f('uq_users_email'))
    )
    op.create_table('company_memberships',
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('role', sa.Enum('owner', 'admin', 'analyst', 'reader', name='role', native_enum=False, create_constraint=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_company_memberships_company_id_companies'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_company_memberships_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('company_id', 'user_id', name=op.f('pk_company_memberships'))
    )
    op.create_index(op.f('ix_company_memberships_user_id'), 'company_memberships', ['user_id'], unique=False)
    op.create_table('import_profiles',
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('definition', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_import_profiles_company_id_companies'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_import_profiles')),
    sa.UniqueConstraint('company_id', 'name', name=op.f('uq_import_profiles_company_id_name')),
    sa.UniqueConstraint('id', 'company_id', name=op.f('uq_import_profiles_id_company_id'))
    )
    op.create_table('import_batches',
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.Column('profile_id', sa.Uuid(), nullable=True),
    sa.Column('profile_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('source_filename', sa.Text(), nullable=False),
    sa.Column('source_sha256', sa.Text(), nullable=False),
    sa.Column('source_size_bytes', sa.BigInteger(), nullable=False),
    sa.Column('status', sa.Enum('completed', 'reverted', name='status', native_enum=False, create_constraint=True), nullable=False),
    sa.Column('summary', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('reverted_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("(status = 'reverted') = (reverted_at IS NOT NULL)", name=op.f('ck_import_batches_reverted_at_matches_status')),
    sa.CheckConstraint("source_sha256 ~ '^[0-9a-f]{64}$'", name=op.f('ck_import_batches_source_sha256_hex')),
    sa.CheckConstraint('source_size_bytes >= 0', name=op.f('ck_import_batches_source_size_not_negative')),
    sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_import_batches_company_id_companies'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_import_batches_created_by_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['profile_id', 'company_id'], ['import_profiles.id', 'import_profiles.company_id'], name=op.f('fk_import_batches_profile_id_company_id_import_profiles')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_import_batches')),
    sa.UniqueConstraint('id', 'company_id', name=op.f('uq_import_batches_id_company_id'))
    )
    op.create_index(op.f('ix_import_batches_company_id_created_at'), 'import_batches', ['company_id', 'created_at'], unique=False)
    op.create_table('sales_lines',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.Column('import_batch_id', sa.Uuid(), nullable=False),
    sa.Column('source_row_number', sa.Integer(), nullable=False),
    sa.Column('external_line_id', sa.Text(), nullable=True),
    sa.Column('transaction_date', sa.DateTime(timezone=True), nullable=False),
    sa.Column('line_type', sa.Enum('sale', 'cancellation', 'return', 'discount', 'shipping', 'fee', 'financial_adjustment', 'inventory_movement', 'other', name='line_type', native_enum=False, create_constraint=True), nullable=False),
    sa.Column('document_id', sa.Text(), nullable=True),
    sa.Column('customer_ref', sa.Text(), nullable=True),
    sa.Column('product_ref', sa.Text(), nullable=True),
    sa.Column('product_name', sa.Text(), nullable=True),
    sa.Column('quantity', sa.Numeric(precision=14, scale=3), nullable=True),
    sa.Column('unit_price', sa.Numeric(precision=18, scale=4), nullable=True),
    sa.Column('amount', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('currency', sa.Text(), nullable=False),
    sa.Column('country_code', sa.Text(), nullable=True),
    sa.Column('country_label', sa.Text(), nullable=True),
    sa.Column('status', sa.Enum('completed', 'pending', 'cancelled', 'returned', 'refunded', name='status', native_enum=False, create_constraint=True), nullable=True),
    sa.Column('status_label', sa.Text(), nullable=True),
    sa.Column('discount_amount', sa.Numeric(precision=18, scale=4), nullable=True),
    sa.Column('tax_amount', sa.Numeric(precision=18, scale=4), nullable=True),
    sa.CheckConstraint("country_code ~ '^[A-Z]{2}$'", name=op.f('ck_sales_lines_country_code_iso')),
    sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name=op.f('ck_sales_lines_currency_iso')),
    sa.CheckConstraint('discount_amount >= 0', name=op.f('ck_sales_lines_discount_amount_not_negative')),
    sa.CheckConstraint('source_row_number >= 1', name=op.f('ck_sales_lines_source_row_number_positive')),
    sa.ForeignKeyConstraint(['import_batch_id', 'company_id'], ['import_batches.id', 'import_batches.company_id'], name=op.f('fk_sales_lines_import_batch_id_company_id_import_batches'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sales_lines')),
    sa.UniqueConstraint('import_batch_id', 'source_row_number', name=op.f('uq_sales_lines_import_batch_id_source_row_number'))
    )
    op.create_index(op.f('ix_sales_lines_company_id_transaction_date'), 'sales_lines', ['company_id', 'transaction_date'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_sales_lines_company_id_transaction_date'), table_name='sales_lines')
    op.drop_table('sales_lines')
    op.drop_index(op.f('ix_import_batches_company_id_created_at'), table_name='import_batches')
    op.drop_table('import_batches')
    op.drop_table('import_profiles')
    op.drop_index(op.f('ix_company_memberships_user_id'), table_name='company_memberships')
    op.drop_table('company_memberships')
    op.drop_table('users')
    op.drop_table('companies')
