"""Backend de las pruebas de punta a punta (T34): la API y el trabajador de verdad,
sobre la base de datos de tests.

1. Toma el candado de la base de datos de tests (POSTGRES_TEST_DB) y la reconstruye
   con las migraciones. Si pytest la está usando, no sigue. Nunca toca la de
   trabajo: Settings no admite que las dos se llamen igual.
2. Crea los usuarios y las empresas de frontend/e2e/seed.json (o de --seed: la
   demostración usa frontend/demo/seed.json). Con --lindera, además, «Lindera Moda» (docs/DEMO.md)
   en la primera cuenta, con ventas hasta ese día: es lo que enseña la página de presentación.
3. Arranca `uvicorn app.main:app` y `python -m app.worker` con USE_TEST_DATABASE=true
   y los archivos originales en storage/e2e/, que también se vacía.
4. Espera hasta que lo paren (Ctrl+C, o Playwright al terminar) y para los dos.

Lo arranca Playwright (frontend/playwright.config.ts); no hace falta lanzarlo a
mano. Comparte la base de datos con pytest: no se ejecutan las dos cosas a la vez.

Uso (desde backend/, con el entorno activado y los contenedores levantados):

    python scripts/e2e_backend.py [--port 8001] [--seed ../frontend/demo/seed.json]
"""

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.engine import create_db_engine  # noqa: E402
from app.db.migrations import claim_test_database, rebuild  # noqa: E402
from app.models import User  # noqa: E402
from app.services import auth, demo_data, demo_seed  # noqa: E402
from app.services.e2e_seed import seed_e2e_data  # noqa: E402

SEED_FILE = ROOT_DIR / "frontend" / "e2e" / "seed.json"
STORAGE_DIR = ROOT_DIR / "storage" / "e2e"
# Para la verificación en dos pasos (D95): solo cifra secretos de la base de datos de tests.
TWO_FACTOR_TEST_KEY = base64.urlsafe_b64encode(b"solo-para-las-pruebas-e2e-32byte").decode()


def prepare_database(engine: Engine, seed_file: Path = SEED_FILE) -> None:
    with engine.begin() as conn:
        rebuild(conn)
    with Session(engine) as session:
        seed_e2e_data(session, json.loads(seed_file.read_text(encoding="utf-8")))


def add_lindera(engine: Engine, seed_file: Path, last_day: date) -> None:
    """La empresa inventada de la demostración, con el histórico confirmado hasta `last_day`."""
    seed = json.loads(seed_file.read_text(encoding="utf-8"))
    # Lo «de esta semana» se escribe, pero no se importa: aquí queda después de `last_day`.
    demo = demo_data.build(last_day + timedelta(days=7))
    with tempfile.TemporaryDirectory() as folder, Session(engine) as session:
        email = auth.normalize_email(seed["users"][0]["email"])
        user_id = session.scalars(select(User.id).where(User.email == email)).one()
        demo_seed.seed(session, user_id=user_id, password=seed["password"], demo=demo,
                       files=demo_data.write(demo, Path(folder)), storage=STORAGE_DIR,
                       say=lambda text: print(text, flush=True))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8001, help="puerto de la API (8001 por defecto)")
    parser.add_argument("--seed", type=Path, default=SEED_FILE,
                        help="usuarios y empresas que crear (por defecto, frontend/e2e/seed.json; "
                             "la demostración usa frontend/demo/seed.json)")
    parser.add_argument("--lindera", type=date.fromisoformat, metavar="AAAA-MM-DD",
                        help="crea también «Lindera Moda», con ventas hasta ese día")
    parser.add_argument("--app-url", default="http://localhost:5174",
                        help="dirección de la web, para los enlaces de los correos")
    args = parser.parse_args()

    settings = get_settings()
    engine = create_db_engine(settings.test_database_url)
    # El candado se queda con esta conexión mientras dure: pytest no puede reconstruir la
    # base de datos debajo de la API y el trabajador (ni al revés).
    lock = engine.connect()
    if not claim_test_database(lock):
        sys.exit(f"pytest está usando la base de datos de tests ({settings.postgres_test_db}). "
                 "Espera a que termine.")
    prepare_database(engine, args.seed)
    print(f"Pruebas de punta a punta: base de datos {settings.postgres_test_db}, reconstruida.",
          flush=True)
    shutil.rmtree(STORAGE_DIR, ignore_errors=True)
    STORAGE_DIR.mkdir(parents=True)
    if args.lindera:
        add_lindera(engine, args.seed, args.lindera)

    env = os.environ | {
        "USE_TEST_DATABASE": "true",
        "STORAGE_BACKEND": "local",
        "STORAGE_DIR": str(STORAGE_DIR),
        "COOKIE_SECURE": "false",
        "TWO_FACTOR_KEY": TWO_FACTOR_TEST_KEY,
        # Los correos, a una carpeta que leen las pruebas; nunca a un servidor (D59).
        "SMTP_HOST": "",
        "MAIL_DIR": str(STORAGE_DIR / "correo"),
        "APP_URL": args.app_url,
        "LOG_LEVEL": "WARNING",
    }
    commands = [
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
         "--port", str(args.port), "--no-access-log"],
        [sys.executable, "-m", "app.worker", "--poll", "0.5"],
    ]
    processes = [subprocess.Popen(command, cwd=BACKEND_DIR, env=env) for command in commands]
    print(f"API en http://127.0.0.1:{args.port} y trabajador en marcha. Ctrl+C para parar.",
          flush=True)
    try:
        # Si uno de los dos se cae, las pruebas no tienen sentido: se para todo.
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        sys.exit("La API o el trabajador se han detenido.")
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            process.wait(timeout=10)
        lock.close()
        engine.dispose()


if __name__ == "__main__":
    main()
