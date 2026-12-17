"""Experimento de K-Means sobre los clientes del RFM (Etapa 5, tareas 5.3 y 5.4, D30 y D31).

Lee la base de datos sin escribir nada, como el usuario de desarrollo, y deja
los resultados en un Markdown: la preparación de las variables, los segmentos
elegidos (D31) con sus limitaciones (tarea 5.4), la evaluación de 2 a 8 grupos
y la descripción de los grupos de cada número. No escribe
identificadores de cliente, solo cifras agregadas.

Uso (desde backend/ con el entorno virtual activado):

    python scripts/segment_experiment.py                       # la única empresa del usuario
    python scripts/segment_experiment.py --company <id> --from 2010-12-10 --to 2011-12-09
    python scripts/segment_experiment.py --output ../docs/SEGMENTATION.md

Sin fechas, usa los 12 meses que terminan en la última venta confirmada, como
el atajo «Últimos 12 meses» del panel (D27).
"""

from __future__ import annotations

import argparse
import sys
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.engine import create_db_engine  # noqa: E402
from app.db.tenancy import enter_company  # noqa: E402
from app.models import Company, CompanyMembership, User  # noqa: E402
from app.services import indicators, rfm, segmentation  # noqa: E402
from app.services.access import require_access  # noqa: E402

DEFAULT_OUTPUT = BACKEND_DIR.parent / "docs" / "SEGMENTATION.md"


def main() -> None:
    parser = argparse.ArgumentParser(description="Experimento de K-Means sobre el RFM")
    parser.add_argument("--company", type=uuid.UUID, help="empresa; por defecto, la única del usuario")
    parser.add_argument("--from", dest="date_from", type=date.fromisoformat)
    parser.add_argument("--to", dest="date_to", type=date.fromisoformat)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    settings = get_settings()
    with Session(create_db_engine(settings.database_url)) as session:
        user = session.scalar(select(User).where(User.email == settings.dev_user_email))
        if user is None:
            sys.exit(f"No existe el usuario de desarrollo «{settings.dev_user_email}».")
        company_id = args.company or _only_company(session, user)
        access = require_access(session, user_id=user.id, company_id=company_id)
        enter_company(session, company_id)
        company_name = session.get(Company, company_id).name

        date_from, date_to = args.date_from, args.date_to
        if date_from is None or date_to is None:
            last = indicators.coverage(session, access=access).last_day
            if last is None:
                sys.exit("La empresa no tiene ventas confirmadas.")
            date_to = date_to or last
            date_from = date_from or _add_months(date_to, -12) + timedelta(days=1)

        started = time.perf_counter()
        summary = rfm.summary(session, access=access, date_from=date_from, date_to=date_to)
        sections = []
        for block in summary.by_currency:
            if not block.available:
                sections.append(f"## {block.currency}\n\nSin segmentación: {block.reason}.\n")
                continue
            customers = segmentation.load_customers(
                session, access=access, currency=block.currency, date_from=date_from,
                date_to=date_to)
            sections.append(_currency_section(block, customers))
        seconds = time.perf_counter() - started
        session.rollback()

    report = _header(company_name, summary.timezone, date_from, date_to, seconds) + "\n".join(sections)
    args.output.write_text(report, encoding="utf-8")
    print(f"Informe en {args.output} ({seconds:.1f} s)")


def _only_company(session: Session, user: User) -> uuid.UUID:
    ids = session.scalars(select(CompanyMembership.company_id)
                          .where(CompanyMembership.user_id == user.id)).all()
    if len(ids) != 1:
        sys.exit(f"El usuario tiene {len(ids)} empresas: indica una con --company.")
    return ids[0]


def _add_months(day: date, months: int) -> date:
    """Mismo día del mes, o el último si no existe (como addMonths del frontend)."""
    month_index = day.year * 12 + day.month - 1 + months
    year, month = divmod(month_index, 12)
    month += 1
    for candidate in range(day.day, 27, -1):
        try:
            return date(year, month, candidate)
        except ValueError:
            continue
    return date(year, month, min(day.day, 28))


def _header(company: str, tz: str, date_from: date, date_to: date, seconds: float) -> str:
    return f"""# Segmentación de clientes con K-Means: experimento

Informe generado por `backend/scripts/segment_experiment.py` (tareas 5.3 y 5.4, decisiones D30 y D31). No editar a mano: se reescribe al ejecutar el script.

- **Empresa:** {company}.
- **Periodo:** del {date_from:%d/%m/%Y} al {date_to:%d/%m/%Y}, en la zona horaria {tz}.
- **Generado:** {datetime.now(timezone.utc):%d/%m/%Y %H:%M} UTC, en {_es(Decimal(seconds).quantize(Decimal("0.1")))} s.
- **Clientes:** los que entran en el RFM (D28 y D29): identificados, con alguna venta en el periodo y ventas netas positivas.
- **Variables (D30):** log(1 + recencia en días), log(pedidos) y log(ventas netas), cada una con media 0 y desviación típica 1.
- **K-Means:** scikit-learn, {segmentation.N_INIT} puntos de partida por semilla. Los grupos salen de la semilla {segmentation.SEEDS[0]}; la estabilidad compara esa semilla con las semillas {", ".join(map(str, segmentation.SEEDS[1:]))} (índice de Rand ajustado: 1 = mismos grupos).
- **Silueta:** de −1 a 1. Cuanto más alta, más separados están los grupos; por debajo de 0,25 apenas hay estructura.
- **Grupos:** numerados por su valor mediano, de menor a mayor. Se describen con lo observado, sin nombres comerciales (`InsightFlow.md` §7.5). Cada medida se da como mediana, con el mínimo y el máximo entre paréntesis.

"""


def _currency_section(block: rfm.CurrencyRfm, customers: list[rfm.CustomerRfm]) -> str:
    currency = block.currency
    features = segmentation.prepare(customers)
    raw = np.array([[np.log1p(c.recency_days), np.log(c.frequency), np.log(float(c.monetary))]
                    for c in customers])
    lines = [f"## {currency}", "",
             f"- **Clientes segmentados:** {_int(len(customers))}.",
             f"- **Cobertura:** el {_es(block.net_sales_with_customer_pct)} % de las ventas netas "
             f"tiene cliente identificado (D29)."]
    if block.coverage_warning:
        lines.append(f"- **Aviso:** {block.coverage_warning}.")
    lines += ["", "### Variables antes de estandarizar", "",
              "| Variable | Media | Desviación típica | Mínimo | Máximo |", "|---|---:|---:|---:|---:|"]
    for name, column in zip(("log(1 + recencia)", "log(pedidos)", "log(ventas netas)"), raw.T):
        lines.append(f"| {name} | {_f(column.mean())} | {_f(column.std())} | {_f(column.min())} "
                     f"| {_f(column.max())} |")

    lines += _chosen_section(block, segmentation.describe(customers))

    evaluation = segmentation.evaluate(features)
    lines += ["", "### Evaluación de 2 a 8 grupos", "",
              "| Grupos | Inercia | Silueta | Estabilidad |", "|---:|---:|---:|---:|"]
    for r in evaluation:
        lines.append(f"| {r.k} | {_f(r.inertia, 1)} | {_f(r.silhouette)} | {_f(r.stability)} |")

    for r in evaluation:
        lines += ["", f"### {r.k} grupos", "",
                  f"| Grupo | Clientes | % | Recencia (días) | Pedidos | Ventas netas ({currency}) |",
                  "|---:|---:|---:|---|---|---|"]
        for g in segmentation.segment(customers, r.k):
            lines.append(
                f"| {g.number} | {_int(g.customers)} | {_es(g.share)} | {_spread(g.recency)} "
                f"| {_spread(g.frequency)} | {_spread(g.monetary, money=True)} |")
    return "\n".join(lines) + "\n"


def _chosen_section(block: rfm.CurrencyRfm, result: segmentation.Segmentation) -> list[str]:
    """Los segmentos elegidos (D31): cada uno frente a todos los clientes, y las limitaciones."""
    currency, everyone = block.currency, result.overall
    lines = ["", f"### Segmentos elegidos: {result.k} grupos (D31)", "",
             f"Silueta media {_f(result.silhouette)} y estabilidad {_f(result.stability)}. "
             "Cada cifra es la mediana del grupo; entre paréntesis, la de todos los clientes.", "",
             f"| Grupo | Clientes | Parte de las ventas netas | Última compra | Pedidos "
             f"| Ventas netas por cliente ({currency}) | Silueta |", "|---:|---:|---:|---|---|---|---:|"]
    for g in result.groups:
        lines.append(
            f"| {g.number} | {_int(g.customers)} ({_es(g.share)} %) "
            f"| {_es(g.net_sales_share)} % | hace {_num(g.recency.median)} días "
            f"({_num(everyone.recency.median)}) | {_num(g.frequency.median)} "
            f"({_num(everyone.frequency.median)}) | {_money(g.monetary.median)} "
            f"({_money(everyone.monetary.median)}) "
            f"| {'—' if g.silhouette is None else _f(g.silhouette)} |")
    lines += ["", "Rango de cada medida en cada grupo (mínimo – máximo):", ""]
    for g in result.groups:
        lines.append(f"- **Grupo {g.number}:** última compra hace {_num(g.recency.min)} – "
                     f"{_num(g.recency.max)} días; {_num(g.frequency.min)} – "
                     f"{_num(g.frequency.max)} pedidos; {_money(g.monetary.min)} – "
                     f"{_money(g.monetary.max)} {currency}.")

    weakest = min((g for g in result.groups if g.silhouette is not None),
                  key=lambda g: g.silhouette)
    lines += ["", "#### Limitaciones", "",
              f"- **Estructura:** la silueta media es {_f(result.silhouette)}. "
              f"{_structure(result.silhouette)} El grupo más difuso es el {weakest.number} "
              f"(silueta {_f(weakest.silhouette)}): sus clientes están más cerca de los grupos "
              "vecinos que los de los demás.",
              f"- **Clientes que no entran:** solo los identificados con alguna venta y ventas "
              f"netas positivas. El {_es(block.net_sales_with_customer_pct)} % de las ventas "
              f"netas tiene cliente identificado (D29); {_int(block.excluded_without_sale)} "
              f"clientes sin ninguna venta y {_int(block.excluded_without_positive_value)} con "
              "ventas netas 0 o negativas quedan fuera (D28).",
              "- **Periodo:** los grupos describen este periodo. Con otro periodo, la recencia, "
              "los pedidos y el valor cambian, y los grupos también.",
              "- **Moneda:** cada moneda se segmenta por separado (D24).",
              "- **Lo que no dicen:** los grupos agrupan por recencia, pedidos y valor; no "
              "explican por qué compra cada cliente ni predicen qué hará."]
    return lines


def _structure(silhouette: float) -> str:
    """Lectura habitual de la silueta media (Kaufman y Rousseeuw)."""
    if silhouette < 0.25:
        return ("Por debajo de 0,25 no hay estructura apreciable: los grupos son una forma de "
                "partir a los clientes, no grupos que existan en los datos.")
    if silhouette < 0.5:
        return ("Entre 0,25 y 0,50 la estructura es débil: los clientes forman un continuo, y "
                "los grupos lo parten de forma razonable, pero no son grupos naturales bien "
                "separados.")
    if silhouette < 0.7:
        return "Entre 0,50 y 0,70 la estructura es razonable: los grupos están separados."
    return "Desde 0,70 la estructura es fuerte: los grupos están bien separados."


def _spread(s: segmentation.Spread, money: bool = False) -> str:
    fmt = _money if money else _num
    return f"{fmt(s.median)} ({fmt(s.min)} – {fmt(s.max)})"


def _num(value: Decimal) -> str:
    value = Decimal(value)
    return _int(int(value)) if value == value.to_integral_value() else _es(value.normalize())


def _money(value: Decimal) -> str:
    whole, _, cents = f"{Decimal(value).quantize(Decimal('0.01')):.2f}".partition(".")
    return f"{_int(int(whole))},{cents}" if not whole.startswith("-") else f"-{_int(-int(whole))},{cents}"


def _int(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def _f(value: float, places: int = 3) -> str:
    return _es(f"{value:.{places}f}")


def _es(value) -> str:
    return str(value).replace(".", ",")


if __name__ == "__main__":
    main()
