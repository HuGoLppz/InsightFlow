"""Ejecuta el pipeline de importación sobre un archivo y muestra el informe.

No guarda nada en base de datos: es el prototipo de la Etapa 1.

Uso (desde backend/ con el entorno virtual activado):

    python scripts/run_import.py
    python scripts/run_import.py sample-data/examples/online_retail_cases.csv
    python scripts/run_import.py --report informe.md --export-csv sample-data/processed/lineas.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from dataclasses import astuple, fields
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.services.imports.canonical import CanonicalLine  # noqa: E402
from app.services.imports.pipeline import SourceFormatError, run_import  # noqa: E402
from app.services.imports.profiles.online_retail import ONLINE_RETAIL  # noqa: E402
from app.services.imports.report import render_report  # noqa: E402

PROFILES = {"online_retail": ONLINE_RETAIL}
DEFAULT_INPUT = BACKEND_DIR / "sample-data" / "raw" / "Online Retail.xlsx"


def export_csv(lines: list[CanonicalLine], path: Path) -> None:
    """Exporta las líneas canónicas. Contiene identificadores de cliente: no subir a Git."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(f.name for f in fields(CanonicalLine))
        for line in lines:
            writer.writerow("" if v is None else v for v in astuple(line))


def main() -> None:
    parser = argparse.ArgumentParser(description="Prototipo de importación de InsightFlow")
    parser.add_argument("input", type=Path, nargs="?", default=DEFAULT_INPUT)
    parser.add_argument("--profile", choices=sorted(PROFILES), default="online_retail")
    parser.add_argument("--report", type=Path, help="guardar el informe en este archivo Markdown")
    parser.add_argument("--export-csv", type=Path, help="exportar las líneas canónicas a CSV")
    args = parser.parse_args()

    started = time.perf_counter()
    try:
        result = run_import(args.input, PROFILES[args.profile])
    except (SourceFormatError, FileNotFoundError) as exc:
        raise SystemExit(f"No se puede importar: {exc}") from None
    elapsed = time.perf_counter() - started

    report = render_report(result)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report, encoding="utf-8")
        print(f"Informe guardado en {args.report}")
    else:
        print(report)
    if args.export_csv:
        export_csv(result.lines, args.export_csv)
        print(f"Líneas exportadas a {args.export_csv}")
    print(f"Tiempo: {elapsed:.1f} s")


if __name__ == "__main__":
    main()
