"""importes del resumen por moneda

El resumen de una carga guardaba un importe por tipo de línea, sumando todas las
monedas (contra D24). Ahora guarda `amount_by_currency`: moneda → tipo → importe.

Las cargas ya guardadas se convierten así (T37):
- con una sola moneda, sus importes eran de esa moneda: se guardan bajo ella;
- con varias, la suma mezclaba monedas y no se puede separar: se queda vacío.
  La pantalla ya no los mostraba.

Revision ID: c526ddfa23c4
Revises: 174259237041
Create Date: 2026-12-18 22:51:00+00:00

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c526ddfa23c4'
down_revision: Union[str, Sequence[str], None] = '174259237041'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        UPDATE import_batches
        SET summary = (summary - 'amount_by_line_type') || jsonb_build_object(
            'amount_by_currency',
            CASE WHEN jsonb_array_length(summary -> 'currencies') = 1
                 THEN jsonb_build_object(summary -> 'currencies' ->> 0, summary -> 'amount_by_line_type')
                 ELSE '{}'::jsonb END)
        WHERE summary ? 'amount_by_line_type'
    """)


def downgrade() -> None:
    # Vuelta al formato anterior. Con varias monedas queda vacío: no se vuelven a mezclar.
    op.execute("""
        UPDATE import_batches
        SET summary = (summary - 'amount_by_currency') || jsonb_build_object(
            'amount_by_line_type',
            CASE WHEN jsonb_array_length(summary -> 'currencies') = 1
                 THEN COALESCE(summary -> 'amount_by_currency' -> (summary -> 'currencies' ->> 0), '{}'::jsonb)
                 ELSE '{}'::jsonb END)
        WHERE summary ? 'amount_by_currency'
    """)
