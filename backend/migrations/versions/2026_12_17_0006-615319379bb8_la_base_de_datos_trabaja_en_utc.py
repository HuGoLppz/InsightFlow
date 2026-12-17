"""la base de datos trabaja en UTC (etapa E, tarea E9)

Hasta ahora cada conexión pedía UTC al abrirse (parámetro de arranque
`options`). Detrás de un intermediario como PgBouncer ese parámetro no siempre
se acepta (PgBouncer 1.26 sí; otros y versiones antiguas, no), y en modo
PgBouncer la aplicación no lo envía. Por eso la zona horaria la fija también la
propia base de datos para toda conexión nueva. Es la base de datos en la que se
aplica la migración: la de trabajo o la de tests.

Revision ID: 615319379bb8
Revises: 0af1b685c72e
Create Date: 2026-12-17 00:06:58.702689+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '615319379bb8'
down_revision: Union[str, Sequence[str], None] = '0af1b685c72e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("DO $$ BEGIN "
               "EXECUTE format('ALTER DATABASE %I SET TimeZone TO ''UTC''', current_database()); "
               "END $$")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DO $$ BEGIN "
               "EXECUTE format('ALTER DATABASE %I RESET TimeZone', current_database()); "
               "END $$")
