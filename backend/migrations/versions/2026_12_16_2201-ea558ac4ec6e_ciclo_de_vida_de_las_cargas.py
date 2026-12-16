"""ciclo de vida de las cargas

Estados de la cola y de la revisión antes de confirmar (tarea 3.4, T9 y D20).
Las cargas «completed» de antes pasan a «confirmed»: ya contaban en los datos.

Revision ID: ea558ac4ec6e
Revises: 18145a0c3b9f
Create Date: 2026-12-16 22:01:08.961081+00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'ea558ac4ec6e'
down_revision: Union[str, Sequence[str], None] = '18145a0c3b9f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_STATUSES = ('queued', 'processing', 'pending_review', 'confirmed', 'discarded', 'failed',
                'reverted')
OLD_STATUSES = ('completed', 'reverted')

CHECKS = {
    'confirmed_at_matches_status':
        "(status IN ('confirmed', 'reverted')) = (confirmed_at IS NOT NULL)",
    'discarded_at_matches_status': "(status = 'discarded') = (discarded_at IS NOT NULL)",
    'failed_has_reason': "status <> 'failed' OR failure_reason IS NOT NULL",
    'summary_once_processed':
        "status NOT IN ('pending_review', 'confirmed', 'reverted') OR summary IS NOT NULL",
    'processing_has_start': "status <> 'processing' OR processing_started_at IS NOT NULL",
    'attempts_not_negative': 'attempts >= 0',
}


def _status_check(statuses: tuple[str, ...]) -> str:
    return 'status IN (' + ', '.join(f"'{s}'" for s in statuses) + ')'


def upgrade() -> None:
    op.add_column('import_batches', sa.Column('attempts', sa.Integer(), server_default='0', nullable=False))
    op.add_column('import_batches', sa.Column('processing_started_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('import_batches', sa.Column('failure_reason', sa.Text(), nullable=True))
    op.add_column('import_batches', sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('import_batches', sa.Column('discarded_at', sa.DateTime(timezone=True), nullable=True))

    # Estados nuevos: se cambia la lista permitida y se convierten los datos antes
    # de añadir las reglas que dependen de ellos.
    op.drop_constraint(op.f('ck_import_batches_status'), 'import_batches', type_='check')
    op.alter_column('import_batches', 'status', existing_type=sa.VARCHAR(length=9),
                    type_=sa.VARCHAR(length=14), existing_nullable=False)
    op.execute("UPDATE import_batches SET status = 'confirmed' WHERE status = 'completed'")
    # Las cargas de antes se confirmaban al guardarse: la mejor fecha es la de creación.
    op.execute("UPDATE import_batches SET confirmed_at = created_at "
               "WHERE status IN ('confirmed', 'reverted')")
    op.create_check_constraint(op.f('ck_import_batches_status'), 'import_batches',
                               _status_check(NEW_STATUSES))

    op.alter_column('import_batches', 'summary',
                    existing_type=postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    for name, condition in CHECKS.items():
        op.create_check_constraint(op.f(f'ck_import_batches_{name}'), 'import_batches', condition)
    op.create_index(op.f('ix_import_batches_queue'), 'import_batches', ['created_at'], unique=False,
                    postgresql_where=sa.text("status IN ('queued', 'processing')"))


def downgrade() -> None:
    # Solo es reversible sin pérdida si no hay cargas en los estados nuevos: las que
    # no estaban confirmadas o revertidas no tienen equivalente en el esquema anterior.
    op.execute("DO $$ BEGIN IF EXISTS (SELECT 1 FROM import_batches WHERE status NOT IN "
               "('confirmed', 'reverted')) THEN RAISE EXCEPTION 'Hay cargas en estados que el "
               "esquema anterior no admite; descártalas o bórralas antes de deshacer esta "
               "migración'; END IF; END $$")
    op.drop_index(op.f('ix_import_batches_queue'), table_name='import_batches',
                  postgresql_where=sa.text("status IN ('queued', 'processing')"))
    for name in CHECKS:
        op.drop_constraint(op.f(f'ck_import_batches_{name}'), 'import_batches', type_='check')
    op.alter_column('import_batches', 'summary',
                    existing_type=postgresql.JSONB(astext_type=sa.Text()), nullable=False)
    op.drop_constraint(op.f('ck_import_batches_status'), 'import_batches', type_='check')
    op.execute("UPDATE import_batches SET status = 'completed' WHERE status = 'confirmed'")
    op.alter_column('import_batches', 'status', existing_type=sa.VARCHAR(length=14),
                    type_=sa.VARCHAR(length=9), existing_nullable=False)
    op.create_check_constraint(op.f('ck_import_batches_status'), 'import_batches',
                               _status_check(OLD_STATUSES))
    op.drop_column('import_batches', 'discarded_at')
    op.drop_column('import_batches', 'confirmed_at')
    op.drop_column('import_batches', 'failure_reason')
    op.drop_column('import_batches', 'processing_started_at')
    op.drop_column('import_batches', 'attempts')
