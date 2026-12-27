"""Cuentas de InsightFlow: crear usuarios, restablecer contraseñas y dar acceso (D33).

Las cuentas se crean aquí, salvo que el registro esté abierto (SIGNUP_ENABLED, D94). Las que
se crean aquí no caducan. La contraseña se pide dos veces por la terminal, sin mostrarla.

Uso (desde backend/ con el entorno virtual activado y la base de datos migrada):

    python scripts/users.py crear ana@tienda.example --nombre "Ana" --empresa <id> --rol analyst
    python scripts/users.py clave ana@tienda.example
    python scripts/users.py acceso ana@tienda.example --empresa <id> --rol admin
    python scripts/users.py quitar-dos-pasos ana@tienda.example
    python scripts/users.py ampliar ana@tienda.example 30
    python scripts/users.py ampliar ana@tienda.example --sin-limite

`ampliar` cambia el final de la prueba de la cuenta y de las empresas en prueba de las que es
propietaria.

Antes de quitarle a alguien la verificación en dos pasos (D95), comprueba que quien lo pide es
esa persona, y no por correo: es lo que intentaría quien ya tiene su contraseña.

Roles: owner, admin, analyst, reader (InsightFlow.md §5).
"""

import getpass
import sys
from pathlib import Path

from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.db.engine import get_engine  # noqa: E402
from app.services.user_admin import UserAdminError, run  # noqa: E402


def main() -> None:
    with Session(get_engine()) as session:
        try:
            print(run(sys.argv[1:], session, getpass.getpass))
        except UserAdminError as exc:
            sys.exit(f"Error: {exc}.")


if __name__ == "__main__":
    main()
