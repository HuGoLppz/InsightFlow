"""semana y año de la empresa (D114)

El día en que empieza la semana (0 = lunes) y el mes en que empieza el año. No cambia ningún
dato: los totales precalculados son por tramos de 15 minutos y sirven con cualquier semana.

Revision ID: d1a4c7e92b30
Revises: c9d4e1f8a270
Create Date: 2026-12-27 21:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd1a4c7e92b30'
down_revision: Union[str, Sequence[str], None] = 'c9d4e1f8a270'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('companies', sa.Column('week_start', sa.SmallInteger(), server_default='0',
                                         nullable=False))
    op.add_column('companies', sa.Column('year_start_month', sa.SmallInteger(), server_default='1',
                                         nullable=False))
    op.create_check_constraint(op.f('ck_companies_week_start_is_a_day'), 'companies',
                               'week_start BETWEEN 0 AND 6')
    op.create_check_constraint(op.f('ck_companies_year_start_is_a_month'), 'companies',
                               'year_start_month BETWEEN 1 AND 12')


def downgrade() -> None:
    op.drop_constraint(op.f('ck_companies_year_start_is_a_month'), 'companies', type_='check')
    op.drop_constraint(op.f('ck_companies_week_start_is_a_day'), 'companies', type_='check')
    op.drop_column('companies', 'year_start_month')
    op.drop_column('companies', 'week_start')
