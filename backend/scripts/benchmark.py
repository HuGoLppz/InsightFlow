"""Mide la importación y los indicadores con Online Retail (etapa E, tarea E1).

Sirve para comparar antes y después de cada mejora de escalabilidad. Trabaja en
la base de datos de TESTS (POSTGRES_TEST_DB), nunca en la de trabajo, y borra al
terminar todo lo que crea.

Mide:
- importación: segundos y memoria máxima del proceso al procesar el archivo;
- confirmación: segundos;
- indicadores: mediana de varias consultas del panel (resumen de todo el año y
  evolución mensual y diaria);
- incidencias: la última página pedida con offset (como antes de la tarea E7) y
  con cursor;
- revertir la primera carga: lo que tarda la petición y lo que tarda después el
  trabajador en borrar sus líneas por bloques (tarea E4).

Uso (desde backend/, con el entorno activado y PostgreSQL levantado):

    python scripts/benchmark.py              # Online Retail una vez (541.909 líneas)
    python scripts/benchmark.py --copies 3   # tres cargas del mismo archivo
"""

from __future__ import annotations

import argparse
import statistics
import sys
import tempfile
import time
import uuid
from datetime import date
from pathlib import Path

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.engine import create_db_engine  # noqa: E402
from app.db.migrations import upgrade  # noqa: E402
from app.models import Company, CompanyMembership, Role, SalesLine, User  # noqa: E402
from app.services import indicators  # noqa: E402
from app.services.access import require_access  # noqa: E402
from app.services.imports.cleanup import purge_next  # noqa: E402
from app.services.imports.persistence import page_batch_issues  # noqa: E402
from app.services.imports.persistence import revert_batch  # noqa: E402
from app.services.imports.profiles import load_builtin_profile  # noqa: E402
from app.services.imports.queue import (claim_next_batch, confirm_batch,  # noqa: E402
                                        enqueue_import, process_batch)

DATASET = BACKEND_DIR / "sample-data" / "raw" / "Online Retail.xlsx"
YEAR = (date(2010, 12, 1), date(2011, 12, 9))


def peak_memory_mb() -> float | None:
    """Memoria máxima que ha usado este proceso desde que arrancó, en MB."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        get_info = kernel32.K32GetProcessMemoryInfo
        get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        get_info.restype = wintypes.BOOL
        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        if not get_info(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return None
        return counters.PeakWorkingSetSize / 2**20
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2**20 if sys.platform == "darwin" else peak / 2**10


def timed(function, repeat: int) -> float:
    """Mediana en milisegundos de `repeat` ejecuciones."""
    durations = []
    for _ in range(repeat):
        started = time.perf_counter()
        function()
        durations.append((time.perf_counter() - started) * 1000)
    return statistics.median(durations)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--copies", type=int, default=1, help="cargas de Online Retail (1)")
    parser.add_argument("--repeat", type=int, default=5, help="repeticiones por consulta (5)")
    args = parser.parse_args()
    if not DATASET.exists():
        sys.exit(f"No se encuentra {DATASET}")

    engine = create_db_engine(get_settings().test_database_url)
    with engine.begin() as conn:
        upgrade(conn)

    with Session(engine) as session, tempfile.TemporaryDirectory() as storage:
        storage_dir = Path(storage)
        user = User(email=f"benchmark-{uuid.uuid4()}@insightflow.local", display_name="Benchmark")
        company = Company(name=f"Benchmark {uuid.uuid4()}")
        session.add_all([user, company])
        session.flush()
        session.add(CompanyMembership(company_id=company.id, user_id=user.id, role=Role.OWNER))
        session.commit()
        access = require_access(session, user_id=user.id, company_id=company.id)
        try:
            profile = load_builtin_profile("online_retail")
            batch_ids = []
            for copy in range(1, args.copies + 1):
                batch = enqueue_import(session, access=access, path=DATASET, profile=profile,
                                       storage_dir=storage_dir, allow_duplicate_file=True)
                batch_ids.append(batch.id)
                claim = claim_next_batch(session)
                started = time.perf_counter()
                status = process_batch(session, claim, storage_dir=storage_dir)
                processed = time.perf_counter() - started
                started = time.perf_counter()
                confirm_batch(session, access=access, batch_id=batch.id)
                confirmed = time.perf_counter() - started
                print(f"Carga {copy}: {status.value}, procesada en {processed:.1f} s, "
                      f"confirmada en {confirmed:.2f} s")
            memory = peak_memory_mb()
            lines = session.scalar(select(func.count()).where(SalesLine.company_id == company.id))
            session.commit()

            print(f"\nLíneas de la empresa: {lines:,}".replace(",", "."))
            print(f"Memoria máxima del proceso: "
                  f"{'desconocida' if memory is None else f'{memory:.0f} MB'}")
            print(f"\nIndicadores (mediana de {args.repeat} consultas):")
            queries = {
                "resumen del año, con periodo anterior": lambda: indicators.summary(
                    session, access=access, date_from=YEAR[0], date_to=YEAR[1]),
                "evolución mensual": lambda: indicators.evolution(
                    session, access=access, date_from=YEAR[0], date_to=YEAR[1],
                    granularity=indicators.Granularity.MONTH),
                "evolución diaria": lambda: indicators.evolution(
                    session, access=access, date_from=YEAR[0], date_to=YEAR[1],
                    granularity=indicators.Granularity.DAY),
            }
            for name, query in queries.items():
                query()     # La primera calienta la caché de PostgreSQL.
                print(f"  {name}: {timed(query, args.repeat):.0f} ms")

            # Última página de incidencias de la primera carga: offset frente a cursor.
            page_size = 100
            cursor = None
            while True:
                page = page_batch_issues(session, access=access, batch_id=batch_ids[0],
                                         limit=page_size, after=cursor)
                if page.next_cursor is None:
                    break
                cursor = page.next_cursor
            total = session.scalar(text(
                "SELECT count(*) FROM import_issues WHERE import_batch_id = :b"), {"b": batch_ids[0]})
            last_offset = (total - 1) // page_size * page_size
            by_offset = timed(lambda: session.execute(text(
                "SELECT * FROM import_issues WHERE import_batch_id = :b "
                "ORDER BY coalesce(source_row_number, 0), id LIMIT :n OFFSET :o"),
                {"b": batch_ids[0], "n": page_size, "o": last_offset}).all(), args.repeat)
            by_cursor = timed(lambda: page_batch_issues(
                session, access=access, batch_id=batch_ids[0], limit=page_size, after=cursor),
                args.repeat)
            print(f"\nIncidencias, última página de {page_size} de {total}: offset "
                  f"{by_offset:.1f} ms, cursor {by_cursor:.1f} ms")

            started = time.perf_counter()
            revert_batch(session, access=access, batch_id=batch_ids[0])
            print(f"\nRevertir la primera carga (petición): "
                  f"{(time.perf_counter() - started) * 1000:.0f} ms")
            chunks, longest, started = 0, 0.0, time.perf_counter()
            while True:
                chunk_started = time.perf_counter()
                if purge_next(session, storage_dir=storage_dir) is None:
                    break
                chunks += 1
                longest = max(longest, time.perf_counter() - chunk_started)
            print(f"Borrado en segundo plano: {time.perf_counter() - started:.1f} s en {chunks} "
                  f"bloques; el más largo, {longest:.2f} s")
        finally:
            session.rollback()
            session.execute(delete(Company).where(Company.id == company.id))
            session.execute(delete(User).where(User.id == user.id))
            session.commit()


if __name__ == "__main__":
    main()
