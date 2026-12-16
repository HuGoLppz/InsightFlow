"""totales precalculados de las ventas (etapa E, tarea E2)

Dos tablas que mantiene la base de datos con disparadores por sentencia:
- al insertar líneas (también con COPY), se suman a sales_buckets y se apuntan
  sus documentos con venta en sales_documents;
- al borrar líneas, desaparecen los totales de sus cargas: las líneas de una
  carga solo se borran enteras (revertir, descartar);
- las líneas no se modifican: un UPDATE da error, porque dejaría los totales
  desfasados.

Las listas de tipos de línea copian NET_SALES_TYPES y UNIT_TYPES de
app/services/indicators.py en el momento de esta migración (D1, D24). Si
cambian, hará falta otra migración que recree las funciones y los totales; un
test compara ambas listas.

Revision ID: c62714b8d6fa
Revises: 9b85c6e0aafc
Create Date: 2026-12-16 23:08:55.252855+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c62714b8d6fa'
down_revision: Union[str, Sequence[str], None] = '9b85c6e0aafc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NET_TYPES = "('sale', 'cancellation', 'return', 'discount')"
UNIT_TYPES = "('sale', 'cancellation', 'return')"
BUCKET = "date_bin('15 minutes', transaction_date, TIMESTAMPTZ '2000-01-01 00:00:00+00')"


def _bucket_rows(source: str) -> str:
    return f"""
        SELECT company_id, import_batch_id, currency, {BUCKET},
               count(*),
               coalesce(sum(amount) FILTER (WHERE line_type IN {NET_TYPES}), 0),
               count(*) FILTER (WHERE line_type IN {NET_TYPES}),
               coalesce(sum(quantity) FILTER (WHERE line_type IN {UNIT_TYPES}), 0),
               count(*) FILTER (WHERE line_type = 'sale' AND document_id IS NULL),
               count(*) FILTER (WHERE line_type IN {UNIT_TYPES} AND quantity IS NULL),
               min(transaction_date)
        FROM {source}
        GROUP BY company_id, import_batch_id, currency, {BUCKET}"""


def _document_rows(source: str) -> str:
    return f"""
        SELECT DISTINCT company_id, import_batch_id, currency, {BUCKET}, document_id
        FROM {source}
        WHERE line_type = 'sale' AND document_id IS NOT NULL"""


BUCKET_COLUMNS = ("company_id, import_batch_id, currency, bucket_start, line_count, net_amount, "
                  "net_line_count, units, sales_without_document, unit_lines_without_quantity, "
                  "first_transaction_at")
DOCUMENT_COLUMNS = "company_id, import_batch_id, currency, bucket_start, document_id"


def _create_aggregation() -> None:
    op.execute(f"""
        CREATE FUNCTION sales_lines_add_to_totals() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            INSERT INTO sales_buckets AS b ({BUCKET_COLUMNS})
            {_bucket_rows("new_lines")}
            ON CONFLICT (import_batch_id, currency, bucket_start) DO UPDATE SET
                line_count = b.line_count + excluded.line_count,
                net_amount = b.net_amount + excluded.net_amount,
                net_line_count = b.net_line_count + excluded.net_line_count,
                units = b.units + excluded.units,
                sales_without_document = b.sales_without_document + excluded.sales_without_document,
                unit_lines_without_quantity =
                    b.unit_lines_without_quantity + excluded.unit_lines_without_quantity,
                first_transaction_at = least(b.first_transaction_at, excluded.first_transaction_at);
            INSERT INTO sales_documents ({DOCUMENT_COLUMNS})
            {_document_rows("new_lines")}
            ON CONFLICT DO NOTHING;
            RETURN NULL;
        END $$""")
    op.execute("""
        CREATE FUNCTION sales_lines_remove_totals() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            DELETE FROM sales_buckets
            WHERE import_batch_id IN (SELECT DISTINCT import_batch_id FROM old_lines);
            DELETE FROM sales_documents
            WHERE import_batch_id IN (SELECT DISTINCT import_batch_id FROM old_lines);
            RETURN NULL;
        END $$""")
    op.execute("""
        CREATE FUNCTION sales_lines_are_immutable() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'las líneas de venta no se modifican: los totales precalculados '
                            'se calculan al insertarlas (tarea E2)';
        END $$""")
    op.execute("""
        CREATE TRIGGER sales_lines_add_to_totals AFTER INSERT ON sales_lines
        REFERENCING NEW TABLE AS new_lines
        FOR EACH STATEMENT EXECUTE FUNCTION sales_lines_add_to_totals()""")
    op.execute("""
        CREATE TRIGGER sales_lines_remove_totals AFTER DELETE ON sales_lines
        REFERENCING OLD TABLE AS old_lines
        FOR EACH STATEMENT EXECUTE FUNCTION sales_lines_remove_totals()""")
    op.execute("""
        CREATE TRIGGER sales_lines_are_immutable BEFORE UPDATE ON sales_lines
        FOR EACH STATEMENT EXECUTE FUNCTION sales_lines_are_immutable()""")


def _backfill() -> None:
    """Totales de las líneas que ya existían antes de esta migración."""
    op.execute(f"INSERT INTO sales_buckets ({BUCKET_COLUMNS}) {_bucket_rows('sales_lines')}")
    op.execute(f"INSERT INTO sales_documents ({DOCUMENT_COLUMNS}) "
               f"{_document_rows('sales_lines')}")


def upgrade() -> None:
    """Upgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    op.create_table('sales_buckets',
    sa.Column('import_batch_id', sa.Uuid(), nullable=False),
    sa.Column('currency', sa.Text(), nullable=False),
    sa.Column('bucket_start', sa.DateTime(timezone=True), nullable=False),
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.Column('line_count', sa.BigInteger(), nullable=False),
    sa.Column('net_amount', sa.Numeric(), nullable=False),
    sa.Column('net_line_count', sa.BigInteger(), nullable=False),
    sa.Column('units', sa.Numeric(), nullable=False),
    sa.Column('sales_without_document', sa.BigInteger(), nullable=False),
    sa.Column('unit_lines_without_quantity', sa.BigInteger(), nullable=False),
    sa.Column('first_transaction_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['import_batch_id', 'company_id'], ['import_batches.id', 'import_batches.company_id'], name=op.f('fk_sales_buckets_import_batch_id_company_id_import_batches'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('import_batch_id', 'currency', 'bucket_start', name=op.f('pk_sales_buckets'))
    )
    op.create_index(op.f('ix_sales_buckets_company_id_bucket_start'), 'sales_buckets', ['company_id', 'bucket_start'], unique=False)
    op.create_table('sales_documents',
    sa.Column('import_batch_id', sa.Uuid(), nullable=False),
    sa.Column('currency', sa.Text(), nullable=False),
    sa.Column('bucket_start', sa.DateTime(timezone=True), nullable=False),
    sa.Column('document_id', sa.Text(), nullable=False),
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['import_batch_id', 'company_id'], ['import_batches.id', 'import_batches.company_id'], name=op.f('fk_sales_documents_import_batch_id_company_id_import_batches'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('import_batch_id', 'currency', 'bucket_start', 'document_id', name=op.f('pk_sales_documents'))
    )
    op.create_index(op.f('ix_sales_documents_company_id_bucket_start'), 'sales_documents', ['company_id', 'bucket_start'], unique=False)
    # ### end Alembic commands ###
    _create_aggregation()
    _backfill()


def downgrade() -> None:
    """Downgrade schema."""
    for trigger in ("sales_lines_add_to_totals", "sales_lines_remove_totals",
                    "sales_lines_are_immutable"):
        op.execute(f"DROP TRIGGER {trigger} ON sales_lines")
        op.execute(f"DROP FUNCTION {trigger}()")
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_index(op.f('ix_sales_documents_company_id_bucket_start'), table_name='sales_documents')
    op.drop_table('sales_documents')
    op.drop_index(op.f('ix_sales_buckets_company_id_bucket_start'), table_name='sales_buckets')
    op.drop_table('sales_buckets')
    # ### end Alembic commands ###
