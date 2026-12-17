"""seguridad a nivel de fila por empresa (etapa E, tarea E11)

- Rol `insightflow_app`, sin login: el que usa una petición de la API dentro de
  una empresa (app/db/tenancy.py). Puede leer y escribir todas las tablas, salvo
  la de versiones de Alembic.
- Cada tabla con datos de una empresa tiene RLS y la política
  `company_isolation`: ese rol solo ve y escribe filas de la empresa de
  `app.company_id`. Sin empresa, no ve nada.
- El propietario de las tablas (el usuario de la conexión) no está sujeto a las
  políticas: sin FORCE ROW LEVEL SECURITY. Así trabajan el trabajador y los
  scripts, y así puede usarse COPY, que PostgreSQL no admite en tablas cuyas
  políticas se aplican a quien lo ejecuta.

El rol es de todo el servidor de PostgreSQL (lo comparten la base de datos de
trabajo y la de tests): se crea solo si no existe.

Revision ID: 4de2bbca2c71
Revises: 615319379bb8
Create Date: 2026-12-17 00:29:12.000000+00:00

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '4de2bbca2c71'
down_revision: Union[str, Sequence[str], None] = '615319379bb8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "insightflow_app"
# Tabla y columna que dice de qué empresa es cada fila.
TENANT_TABLES = {
    "companies": "id",
    "company_memberships": "company_id",
    "import_profiles": "company_id",
    "import_batches": "company_id",
    "import_issues": "company_id",
    "sales_lines": "company_id",
    "sales_buckets": "company_id",
    "sales_documents": "company_id",
}
CURRENT_COMPANY = "NULLIF(current_setting('app.company_id', true), '')::uuid"


def upgrade() -> None:
    op.execute(f"""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{ROLE}') THEN
                CREATE ROLE {ROLE} NOLOGIN;
            END IF;
        END $$""")
    # Quien se conecta tiene que poder adoptar el rol (un superusuario ya puede).
    op.execute(f"GRANT {ROLE} TO CURRENT_USER")

    op.execute(f"GRANT USAGE ON SCHEMA public TO {ROLE}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {ROLE}")
    op.execute(f"REVOKE ALL ON alembic_version FROM {ROLE}")
    op.execute(f"GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {ROLE}")
    # Las tablas de migraciones futuras, también (su política la exige un test).
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public "
               f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {ROLE}")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE ON SEQUENCES TO {ROLE}")

    for table, column in TENANT_TABLES.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY company_isolation ON {table} TO {ROLE} "
                   f"USING ({column} = {CURRENT_COMPANY}) "
                   f"WITH CHECK ({column} = {CURRENT_COMPANY})")


def downgrade() -> None:
    for table in TENANT_TABLES:
        op.execute(f"DROP POLICY company_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM {ROLE}")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM {ROLE}")
    op.execute(f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {ROLE}")
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {ROLE}")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {ROLE}")
    # El rol se queda: puede tener permisos en otra base de datos del mismo servidor.
