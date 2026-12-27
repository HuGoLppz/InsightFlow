"""coste de cada línea y sus totales (D79)

- `sales_lines.cost_amount`: el coste total de la línea, sin impuestos y con su signo. Las
  líneas ya importadas se quedan sin él: para tenerlo hay que revertir la carga y volver a
  importar el archivo con un perfil que lo lea.
- `sales_buckets`: de las líneas de las ventas netas (D1) que traen su coste, cuánto suman,
  cuánto cuestan y cuántas son. Los tramos que ya existen quedan a 0, que es lo que dicen sus
  líneas. El disparador que suma las líneas nuevas se rehace con las tres columnas.

Añadirlas no reescribe ninguna tabla.

Revision ID: a7c3d91e5b20
Revises: 9c2e7b41d8a5
Create Date: 2026-12-27 09:00:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7c3d91e5b20'
down_revision: Union[str, Sequence[str], None] = '9c2e7b41d8a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Copia de NET_SALES_TYPES y UNIT_TYPES (app/services/indicators.py), como en c62714b8d6fa.
NET_TYPES = "('sale', 'cancellation', 'return', 'discount')"
UNIT_TYPES = "('sale', 'cancellation', 'return')"
BUCKET = "date_bin('15 minutes', transaction_date, TIMESTAMPTZ '2000-01-01 00:00:00+00')"
WITH_COST = f"line_type IN {NET_TYPES} AND cost_amount IS NOT NULL"
# Columna de sales_buckets y cómo se calcula con las líneas nuevas.
TOTALS = [
    ("line_count", "count(*)"),
    ("net_amount", f"coalesce(sum(amount) FILTER (WHERE line_type IN {NET_TYPES}), 0)"),
    ("net_line_count", f"count(*) FILTER (WHERE line_type IN {NET_TYPES})"),
    ("units", f"coalesce(sum(quantity) FILTER (WHERE line_type IN {UNIT_TYPES}), 0)"),
    ("sales_without_document",
     "count(*) FILTER (WHERE line_type = 'sale' AND document_id IS NULL)"),
    ("unit_lines_without_quantity",
     f"count(*) FILTER (WHERE line_type IN {UNIT_TYPES} AND quantity IS NULL)"),
]
COST_TOTALS = [
    ("costed_net_amount", f"coalesce(sum(amount) FILTER (WHERE {WITH_COST}), 0)"),
    ("cost_amount", f"coalesce(sum(cost_amount) FILTER (WHERE {WITH_COST}), 0)"),
    ("costed_line_count", f"count(*) FILTER (WHERE {WITH_COST})"),
]


def _replace_function(totals: list[tuple[str, str]]) -> None:
    """La función del disparador que suma las líneas nuevas, con estos totales."""
    names = ", ".join(name for name, _ in totals)
    values = ",\n                   ".join(value for _, value in totals)
    sums = ",\n                ".join(f"{name} = b.{name} + excluded.{name}" for name, _ in totals)
    op.execute(f"""
        CREATE OR REPLACE FUNCTION sales_lines_add_to_totals() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            INSERT INTO sales_buckets AS b (company_id, import_batch_id, currency, bucket_start,
                                            {names}, first_transaction_at)
            SELECT company_id, import_batch_id, currency, {BUCKET},
                   {values},
                   min(transaction_date)
            FROM new_lines
            GROUP BY company_id, import_batch_id, currency, {BUCKET}
            ON CONFLICT (import_batch_id, currency, bucket_start) DO UPDATE SET
                {sums},
                first_transaction_at = least(b.first_transaction_at, excluded.first_transaction_at);
            INSERT INTO sales_documents (company_id, import_batch_id, currency, bucket_start,
                                         document_id)
            SELECT DISTINCT company_id, import_batch_id, currency, {BUCKET}, document_id
            FROM new_lines
            WHERE line_type = 'sale' AND document_id IS NOT NULL
            ON CONFLICT DO NOTHING;
            RETURN NULL;
        END $$""")


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('sales_lines', sa.Column('cost_amount', sa.Numeric(precision=18, scale=4),
                                           nullable=True))
    op.add_column('sales_buckets', sa.Column('costed_net_amount', sa.Numeric(),
                                             server_default='0', nullable=False))
    op.add_column('sales_buckets', sa.Column('cost_amount', sa.Numeric(), server_default='0',
                                             nullable=False))
    op.add_column('sales_buckets', sa.Column('costed_line_count', sa.BigInteger(),
                                             server_default='0', nullable=False))
    _replace_function(TOTALS + COST_TOTALS)


def downgrade() -> None:
    """Downgrade schema."""
    _replace_function(TOTALS)
    for column in ('costed_line_count', 'cost_amount', 'costed_net_amount'):
        op.drop_column('sales_buckets', column)
    op.drop_column('sales_lines', 'cost_amount')
