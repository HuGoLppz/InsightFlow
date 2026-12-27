"""Evaluación de la estimación de ventas (D112) con datos sintéticos: escribe docs/FORECASTING.md.

Desde backend/:  python scripts/forecast_experiment.py

No toca ninguna base de datos. Cada serie son 48 meses inventados con una semilla fija. Cada
método estima parándose en cada mes desde el 24, mirando solo lo anterior (origen móvil), y se
compara con lo que «pasó» después: son datos que no ha visto.
"""

from __future__ import annotations

import math
import random
import sys
from decimal import Decimal
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import forecast  # noqa: E402

OUTPUT = Path(__file__).resolve().parents[2] / "docs" / "FORECASTING.md"
SEASON = [0.8, 0.75, 0.9, 0.95, 1.0, 0.95, 0.9, 0.85, 1.0, 1.1, 1.25, 1.55]
MONTHS, SEEDS = 48, range(20)


def series(kind: str, seed: int) -> list[float]:
    rng = random.Random(f"{kind}-{seed}")
    values = []
    for t in range(MONTHS):
        level, season, noise = 10000.0, SEASON[t % 12], 0.08
        if kind == "temporada creciente":
            level *= 1.01 ** t
        elif kind == "sin temporada":
            season = 1.0
        elif kind == "corte brusco" and t >= 34:
            level *= 0.5
        elif kind == "muy irregular":
            noise = 0.30
        values.append(max(0.0, level * season * math.exp(rng.gauss(0, noise))))
    return values


KINDS = ["temporada estable", "temporada creciente", "sin temporada", "corte brusco",
         "muy irregular"]


def ours(past: list[float]) -> list[float]:
    return [float(v) for v in forecast.estimates([Decimal(str(round(v, 2))) for v in past])[0]]


def same_month(past: list[float]) -> list[float]:
    return [past[len(past) - 12 + i] for i in range(3)]


def average(past: list[float]) -> list[float]:
    return [sum(past[-12:]) / 12] * 3


def holt_winters(past: list[float]) -> list[float]:
    """Holt-Winters multiplicativo; los tres pesos, los que menos error dan en lo ya visto."""
    def run(alpha, beta, gamma):
        level = sum(past[:12]) / 12
        trend = (sum(past[12:24]) - sum(past[:12])) / 144
        season = [v / level for v in past[:12]]
        error = 0.0
        for t in range(12, len(past)):
            s = season[t - 12]
            error += (past[t] - (level + trend) * s) ** 2
            new = alpha * past[t] / s + (1 - alpha) * (level + trend)
            trend = beta * (new - level) + (1 - beta) * trend
            level = new
            season.append(gamma * past[t] / level + (1 - gamma) * s)
        return error, [max(0.0, (level + h * trend) * season[len(past) - 12 + h - 1])
                       for h in (1, 2, 3)]

    grid = [(a, b, g) for a in (0.1, 0.3, 0.6) for b in (0.01, 0.1) for g in (0.1, 0.3, 0.6)]
    return min((run(*p) for p in grid), key=lambda r: r[0])[1]


METHODS = [("Mismo mes del año anterior", same_month),
           ("**Con crecimiento reciente (la usada)**", ours),
           ("Media de los últimos 12 meses", average),
           ("Holt-Winters", holt_winters)]


def evaluate(method, values: list[float]) -> list[float]:
    """Errores relativos de las estimaciones a 1, 2 y 3 meses desde cada mes a partir del 24."""
    errors = []
    for origin in range(24, len(values)):
        for step, estimate in enumerate(method(values[:origin])):
            if origin + step < len(values) and values[origin + step] > 0:
                errors.append(abs(values[origin + step] - estimate) / values[origin + step])
    return errors


def coverage(values: list[float]) -> tuple[int, int]:
    """Cuántas veces lo real cayó en el margen calculado solo con lo anterior."""
    inside = total = 0
    for origin in range(24, len(values)):
        projection = forecast.project([Decimal(str(round(v, 2))) for v in values[:origin]])
        for step, month in enumerate(projection.months):
            if origin + step < len(values):
                total += 1
                inside += month.low <= Decimal(str(round(values[origin + step], 2))) <= month.high
    return inside, total


def pct(value: float) -> str:
    return f"{value * 100:.1f} %".replace(".", ",")


def main() -> None:
    rows, covered, wins = [], [], {}
    for kind in KINDS:
        data = [series(kind, seed) for seed in SEEDS]
        found = {name: median([e for values in data for e in evaluate(method, values)])
                 for name, method in METHODS}
        rows.append(f"| {kind.capitalize()} | " + " | ".join(pct(found[n]) for n, _ in METHODS) + " |")
        wins[kind] = found
        parts = [coverage(values) for values in data]
        covered.append(f"| {kind.capitalize()} | "
                       f"{pct(sum(p[0] for p in parts) / sum(p[1] for p in parts))} |")

    report = f"""# Estimación de ventas: evaluación

Informe generado por `backend/scripts/forecast_experiment.py` (mejora 12, D112). No editar a mano: se reescribe al ejecutar el script.

- **Datos:** sintéticos. {len(SEEDS)} series de cada tipo, de {MONTHS} meses, con semilla fija. Base de 10.000 al mes, ruido multiplicativo del 8 % (30 % en «muy irregular»), temporada con el máximo en diciembre, crecimiento del 1 % al mes en «creciente» y caída a la mitad en el mes 35 en «corte brusco».
- **Cómo se mide:** origen móvil. Parado en cada mes desde el 24, cada método estima los 3 siguientes mirando solo lo anterior, y se compara con lo que vino. La cifra es la mediana del error sobre lo real.

## Error de cada método (menos es mejor)

| Serie | {" | ".join(n for n, _ in METHODS)} |
|---|{"---:|" * len(METHODS)}
{chr(10).join(rows)}

## El margen

Se calcula como en la aplicación, con los errores pasados de cada momento, y se cuenta cuántas veces lo real cayó dentro. Se busca un 80 %.

| Serie | Lo real dentro del margen |
|---|---:|
{chr(10).join(covered)}

## Qué se decide

- **Se usa la cuenta con crecimiento reciente**, que es la elegida: parte del mismo mes del año anterior y cualquiera puede rehacerla a mano.
- **Holt-Winters acierta más con estos datos**, en los cinco tipos de serie y sobre todo tras un corte brusco. Aun así no se adopta: no parte del mismo mes del año anterior (la regla elegida por el usuario), los datos inventados tienen justo la forma que él supone (nivel por temporada), lo que le favorece, y no hay datos reales de más de 24 meses con los que confirmarlo. Con una tienda real de 3 años o más conviene repetir la comparación.
- La media de los últimos 12 meses ignora la temporada: se descarta.
- Corregir por el crecimiento ayuda cuando hay tendencia; sin ella añade algo de ruido frente a repetir el mismo mes.

## Límites

- Tras un corte brusco el margen abarca mucho menos del 80 %: no hay que fiarse de él en los meses siguientes a un cambio grande.
- Son datos inventados: no dicen cuánto acertará con una tienda real. Para eso está el error que la pantalla mide con los datos de cada empresa.
- Online Retail solo tiene 12 meses, así que no se puede evaluar con datos públicos del proyecto.
- Tras un corte brusco (cierre, obra, cambio de local) tarda hasta un año en ajustarse, y el margen solo se ensancha cuando el error ya se ha visto.
- El mismo mes del año anterior lo arrastra todo: una venta excepcional se repite en la estimación.
- No sabe de fiestas que cambian de mes, como la Semana Santa, ni de campañas.
- Con 24 meses justos, las pruebas con el pasado se hacen con menos historia de la que se usa al estimar.
"""
    OUTPUT.write_text(report, encoding="utf-8", newline="\n")
    print(report)


if __name__ == "__main__":
    main()
