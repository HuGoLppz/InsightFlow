"""informes a medida (D99)

Se guardan como vistas (D103), con la pantalla «report»: solo cambia la lista de pantallas.

Revision ID: b7e2a9c4f1d8
Revises: d5a8c3f1e6b2
Create Date: 2026-12-28 13:00:00+00:00

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'b7e2a9c4f1d8'
down_revision: Union[str, Sequence[str], None] = 'd5a8c3f1e6b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_SCREENS = ('panel', 'products', 'countries', 'origins', 'returns', 'customers', 'schedule')


def _check(screens: tuple[str, ...]) -> None:
    op.drop_constraint(op.f('ck_saved_views_screen'), 'saved_views', type_='check')
    listed = ", ".join(f"'{screen}'" for screen in screens)
    op.create_check_constraint(op.f('ck_saved_views_screen'), 'saved_views', f"screen IN ({listed})")


def upgrade() -> None:
    _check((*_SCREENS, 'report'))


def downgrade() -> None:
    op.execute("DELETE FROM saved_views WHERE screen = 'report'")
    _check(_SCREENS)
