"""idioma de cada persona, y mensajes guardados que se pueden decir en otro (D119)

Revision ID: e4c2a7f95b18
Revises: e4c8a2f7b913
Create Date: 2026-12-28 15:00:00

Las tres columnas quedan vacías en lo que ya hay: quien ya tiene cuenta estrena idioma la próxima
vez que entre, y las incidencias y los motivos de las cargas anteriores se siguen leyendo en español.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e4c2a7f95b18"
down_revision: str | None = "e4c8a2f7b913"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("language", sa.Text(), nullable=True))
    op.create_check_constraint("language_known", "users", "language IN ('es', 'en', 'fr')")
    op.add_column("import_issues", sa.Column("message_i18n", postgresql.JSONB(none_as_null=True), nullable=True))
    op.add_column("import_batches", sa.Column("failure_i18n", postgresql.JSONB(none_as_null=True), nullable=True))


def downgrade() -> None:
    op.drop_column("import_batches", "failure_i18n")
    op.drop_column("import_issues", "message_i18n")
    op.drop_constraint("language_known", "users", type_="check")
    op.drop_column("users", "language")
