"""comparación con otras tiendas (D115)

El sector con el que cada empresa participa (vacío: no participa) y dos tablas de cifras de
grupo, sin ningún identificador de empresa. Las escribe el trabajador, con el rol propietario:
a la aplicación se le quita todo menos leer.

Revision ID: a3c6e9f14b52
Revises: e2b5d8f03a41
Create Date: 2026-12-28 12:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a3c6e9f14b52'
down_revision: Union[str, Sequence[str], None] = 'e2b5d8f03a41'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"


def upgrade() -> None:
    op.add_column('companies', sa.Column('benchmark_sector', sa.Text(), nullable=True))
    op.create_table(
        'benchmark_runs',
        sa.Column('month', sa.Date(), nullable=False),
        sa.Column('computed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'),
                  nullable=False),
        sa.PrimaryKeyConstraint('month', name=op.f('pk_benchmark_runs')),
    )
    op.create_table(
        'benchmark_results',
        sa.Column('month', sa.Date(), nullable=False),
        sa.Column('sector', sa.Text(), nullable=False),
        sa.Column('currency', sa.Text(), nullable=False),
        sa.Column('metric', sa.Text(), nullable=False),
        sa.Column('p25', sa.Numeric(), nullable=False),
        sa.Column('median', sa.Numeric(), nullable=False),
        sa.Column('p75', sa.Numeric(), nullable=False),
        sa.ForeignKeyConstraint(['month'], ['benchmark_runs.month'],
                                name=op.f('fk_benchmark_results_month_benchmark_runs'),
                                ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('month', 'sector', 'currency', 'metric',
                                name=op.f('pk_benchmark_results')),
    )
    for table in ('benchmark_runs', 'benchmark_results'):
        op.execute(f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON {table} FROM {ROLE}")


def downgrade() -> None:
    op.drop_table('benchmark_results')
    op.drop_table('benchmark_runs')
    op.drop_column('companies', 'benchmark_sector')
