"""clientes y productos repetidos (D118)

`merged_codes`: qué códigos de cliente o de producto cuentan como otro. Las líneas no cambian:
la equivalencia se aplica al leerlas. `dismissed_matches`: parecidos que alguien ha descartado.
Las dos, con seguridad a nivel de fila, como las demás tablas con datos de una empresa.

Revision ID: d7b3e9f1a642
Revises: a3c6e9f14b52
Create Date: 2026-12-28 10:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd7b3e9f1a642'
down_revision: Union[str, Sequence[str], None] = 'a3c6e9f14b52'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def _kind() -> sa.Enum:
    return sa.Enum('customer', 'product', name='kind', native_enum=False, create_constraint=True)


def upgrade() -> None:
    op.create_table(
        'merged_codes',
        sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('kind', _kind(), nullable=False),
        sa.Column('code', sa.Text(), nullable=False),
        sa.Column('main_code', sa.Text(), nullable=False),
        sa.Column('joined_to', sa.Text(), nullable=False),
        sa.Column('created_by', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('code <> main_code AND code <> joined_to', name=op.f('ck_merged_codes_not_itself')),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'],
                                name=op.f('fk_merged_codes_company_id_companies'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'],
                                name=op.f('fk_merged_codes_created_by_users'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_merged_codes')),
        sa.UniqueConstraint('company_id', 'kind', 'code', name=op.f('uq_merged_codes_company_id_kind_code')),
    )
    op.create_index(op.f('ix_merged_codes_company_id_kind_main_code'), 'merged_codes',
                    ['company_id', 'kind', 'main_code'])
    op.create_index(op.f('ix_merged_codes_created_by'), 'merged_codes', ['created_by'])
    # PostgreSQL calcula cuántos clientes distintos hay multiplicando los de la línea por los
    # principales de aquí, y con esa cuenta exagerada ordena en disco lo que cabe en memoria: los
    # análisis tardan el doble o más. Decirle que hay uno deja la cuenta en los de la línea. Vale
    # desde el siguiente ANALYZE, que la aplicación hace al unir o separar.
    op.execute("ALTER TABLE merged_codes ALTER COLUMN main_code SET (n_distinct = 1)")
    op.execute(f"GRANT MAINTAIN ON merged_codes TO {ROLE}")
    op.create_table(
        'dismissed_matches',
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('kind', _kind(), nullable=False),
        sa.Column('code_a', sa.Text(), nullable=False),
        sa.Column('code_b', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('code_a < code_b COLLATE "C"', name=op.f('ck_dismissed_matches_codes_in_order')),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'],
                                name=op.f('fk_dismissed_matches_company_id_companies'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('company_id', 'kind', 'code_a', 'code_b', name=op.f('pk_dismissed_matches')),
    )
    for table in ('merged_codes', 'dismissed_matches'):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY company_isolation ON {table} TO {ROLE} "
                   f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")


def downgrade() -> None:
    op.drop_table('dismissed_matches')
    op.drop_table('merged_codes')
