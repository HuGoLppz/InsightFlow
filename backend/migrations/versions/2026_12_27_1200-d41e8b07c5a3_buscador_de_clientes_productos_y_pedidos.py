"""buscador de clientes, productos y pedidos (D87)

`search_entries` guarda, por carga, los clientes, los productos (con cada uno de sus nombres) y
los números de pedido, para buscar sin recorrer las líneas. La mantiene la base de datos con
disparadores por sentencia, como los totales de c62714b8d6fa. Y un índice de sales_lines por
número de documento, para abrir un pedido.

Revision ID: d41e8b07c5a3
Revises: 9c2e7b41d8a5
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd41e8b07c5a3'
down_revision: Union[str, Sequence[str], None] = '9c2e7b41d8a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"
COLUMNS = "company_id, import_batch_id, kind, code, name, name_key, currency, lines, last_at"


def _rows(source: str) -> str:
    """Las entradas de unas líneas. Las listas de tipos son las de D1 (clientes) y D34
    (productos) en el momento de esta migración."""
    return f"""
        SELECT company_id, import_batch_id, kind, code, name, md5(name), currency,
               count(*), max(transaction_date)
        FROM (
            SELECT company_id, import_batch_id, 'customer' AS kind, customer_ref AS code,
                   '' AS name, currency, transaction_date
            FROM {source}
            WHERE customer_ref IS NOT NULL
              AND line_type IN ('sale', 'cancellation', 'return', 'discount')
            UNION ALL
            SELECT company_id, import_batch_id, 'product', product_ref,
                   coalesce(product_name, ''), currency, transaction_date
            FROM {source}
            WHERE product_ref IS NOT NULL
              AND line_type IN ('sale', 'cancellation', 'return')
            UNION ALL
            SELECT company_id, import_batch_id, 'order', document_id, '', '', transaction_date
            FROM {source}
            WHERE document_id IS NOT NULL AND line_type = 'sale'
        ) AS found
        GROUP BY company_id, import_batch_id, kind, code, name, currency"""


def upgrade() -> None:
    op.create_table(
        'search_entries',
        sa.Column('import_batch_id', sa.Uuid(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('code', sa.Text(), nullable=False),
        sa.Column('name_key', sa.Text(), nullable=False),
        sa.Column('currency', sa.Text(), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('lines', sa.BigInteger(), nullable=False),
        sa.Column('last_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['import_batch_id', 'company_id'], ['import_batches.id', 'import_batches.company_id'], name=op.f('fk_search_entries_import_batch_id_company_id_import_batches'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('import_batch_id', 'kind', 'code', 'name_key', 'currency', name=op.f('pk_search_entries')),
    )
    op.create_index(op.f('ix_search_entries_company_id_kind'), 'search_entries', ['company_id', 'kind'])
    op.create_index(op.f('ix_sales_lines_company_id_document_id'), 'sales_lines', ['company_id', 'document_id'], postgresql_where=sa.text('document_id IS NOT NULL'))
    op.execute("ALTER TABLE search_entries ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY company_isolation ON search_entries TO {ROLE} "
               f"USING (company_id = {CURRENT_COMPANY}) WITH CHECK (company_id = {CURRENT_COMPANY})")
    op.execute(f"""
        CREATE FUNCTION sales_lines_add_to_search() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            INSERT INTO search_entries AS e ({COLUMNS})
            {_rows("new_lines")}
            ON CONFLICT (import_batch_id, kind, code, name_key, currency) DO UPDATE SET
                lines = e.lines + excluded.lines,
                last_at = greatest(e.last_at, excluded.last_at);
            RETURN NULL;
        END $$""")
    op.execute("""
        CREATE FUNCTION sales_lines_remove_from_search() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            DELETE FROM search_entries
            WHERE import_batch_id IN (SELECT DISTINCT import_batch_id FROM old_lines);
            RETURN NULL;
        END $$""")
    op.execute("""
        CREATE TRIGGER sales_lines_add_to_search AFTER INSERT ON sales_lines
        REFERENCING NEW TABLE AS new_lines
        FOR EACH STATEMENT EXECUTE FUNCTION sales_lines_add_to_search()""")
    op.execute("""
        CREATE TRIGGER sales_lines_remove_from_search AFTER DELETE ON sales_lines
        REFERENCING OLD TABLE AS old_lines
        FOR EACH STATEMENT EXECUTE FUNCTION sales_lines_remove_from_search()""")
    op.execute(f"INSERT INTO search_entries ({COLUMNS}) {_rows('sales_lines')}")


def downgrade() -> None:
    for name in ("sales_lines_add_to_search", "sales_lines_remove_from_search"):
        op.execute(f"DROP TRIGGER {name} ON sales_lines")
        op.execute(f"DROP FUNCTION {name}()")
    op.drop_index(op.f('ix_sales_lines_company_id_document_id'), table_name='sales_lines')
    op.drop_table('search_entries')
