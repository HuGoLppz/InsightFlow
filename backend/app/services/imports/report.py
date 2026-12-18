"""Informe legible del resultado de una importación (InsightFlow.md §6.6)."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal

from app.services.imports.issues import Level
from app.services.imports.pipeline import ImportResult

_LEVEL_NAMES = {Level.ERROR: "Errores", Level.WARNING: "Advertencias", Level.INFO: "Información"}


def _int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _money(amount: Decimal) -> str:
    text = f"{amount:,.2f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def render_report(result: ImportResult, examples_per_code: int = 5) -> str:
    s = result.summary
    out = [
        f"# Importación: {s.file_name}",
        "",
        f"- SHA-256: `{s.file_sha256}`",
        f"- Periodo: {s.first_transaction:%Y-%m-%d %H:%M} – {s.last_transaction:%Y-%m-%d %H:%M} (UTC)"
        if s.first_transaction else "- Periodo: sin líneas importadas",
        f"- Monedas: {', '.join(s.currencies) or '—'}",
        "",
        "## Filas",
        "",
        "| Leídas | Importadas | Con advertencias | Con errores (no importadas) "
        "| Descartadas: vacías | Descartadas: copia con mismo ID |",
        "|---|---|---|---|---|---|",
        f"| {_int(s.rows_read)} | {_int(s.rows_imported)} | {_int(s.rows_with_warnings)} "
        f"| {_int(s.rows_with_errors)} | {_int(s.rows_empty)} | {_int(s.rows_duplicate_line_id)} |",
        "",
        "## Líneas por tipo",
        "",
        # Un importe por moneda: nunca se suman monedas distintas (D24).
        "| Tipo | Líneas | " + " | ".join(f"Importe en {c}" for c in s.currencies) + " |",
        "|---|---|" + "---|" * len(s.currencies),
    ]
    for line_type, count in s.line_type_counts.items():
        amounts = [s.amount_by_currency[c].get(line_type) for c in s.currencies]
        cells = " | ".join("—" if a is None else _money(a) for a in amounts)
        out.append(f"| `{line_type}` | {_int(count)} | {cells} |")

    for level in (Level.ERROR, Level.WARNING, Level.INFO):
        issues = result.issues_with_level(level)
        out += ["", f"## {_LEVEL_NAMES[level]} ({_int(len(issues))})", ""]
        if not issues:
            out.append("Ninguna.")
            continue
        if level == Level.INFO:
            out += [f"- {issue.message}" for issue in issues if issue.row is None]
            per_row = [issue for issue in issues if issue.row is not None]
            out += [f"- Fila {issue.row}: {issue.message}" for issue in per_row[:examples_per_code]]
            if len(per_row) > examples_per_code:
                out.append(f"- … y {_int(len(per_row) - examples_per_code)} filas más")
            continue

        by_code = Counter(issue.code for issue in issues)
        out += ["| Código | Incidencias |", "|---|---|"]
        out += [f"| `{code}` | {_int(n)} |" for code, n in by_code.most_common()]
        for code in by_code:
            examples = [i for i in issues if i.code == code][:examples_per_code]
            out += ["", f"Ejemplos de `{code}`:", ""]
            out += [f"- Fila {i.row}" + (f", campo `{i.field}`" if i.field else "") + f": {i.message}"
                    for i in examples]
    return "\n".join(out) + "\n"
