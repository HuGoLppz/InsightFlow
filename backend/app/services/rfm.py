"""Cálculo RFM: recencia, frecuencia y valor de cada cliente (InsightFlow.md §7.5, D28).

Las medidas siguen las mismas reglas que los indicadores del panel, para que
las cifras cuadren con ellos:

- solo cuentan las líneas de cargas confirmadas (D23), del periodo en la zona
  horaria de la empresa;
- cada moneda tiene su propio RFM: los importes de monedas distintas no se suman
  (D24);
- recencia: días desde el día de la última venta del cliente hasta el final del
  periodo; frecuencia: documentos distintos con alguna venta, como «Pedidos»;
  valor: ventas netas del cliente según D1.

Solo entran los clientes con alguna venta y valor positivo; los demás, y las
líneas sin cliente, se cuentan aparte. Cada medida se puntúa de 1 a 5 por
quintiles con los empates juntos: 1 + ⌊5 × p / n⌋, con p los clientes con un
valor estrictamente peor y n los que entran.

A diferencia de los indicadores, no hay totales precalculados por cliente: la
consulta recorre las líneas del periodo (índice por empresa y fecha), una sola
vez. Todo se calcula en PostgreSQL; a Python solo llegan los grupos o la página
pedida.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Numeric, cast, func, literal, select, union_all
from sqlalchemy.orm import Session

from app.models import BatchStatus, Company, ImportBatch, SalesLine
from app.services.access import CompanyAccess, Permission
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES
from app.services.pagination import InvalidCursor, Page, decode_cursor, encode_cursor

SCORES = (1, 2, 3, 4, 5)

DEFINITIONS = {
    "recency": "Días desde el día de la última venta del cliente hasta el último día del "
               "periodo. 0 si compró ese día.",
    "frequency": "Pedidos del cliente: documentos distintos con al menos una línea de venta.",
    "monetary": "Ventas netas del cliente: ventas + anulaciones + devoluciones + descuentos (D1).",
    "score": "De 1 a 5 por quintiles entre los clientes del periodo y la moneda: "
             "1 + ⌊5 × p / n⌋, con p los clientes con un valor peor y n los clientes. "
             "Los empates tienen la misma puntuación. 5 es lo mejor: más reciente, más pedidos, "
             "más valor.",
    "customers": "Clientes identificados con alguna venta en el periodo y ventas netas "
                 "positivas (D28).",
}


@dataclass(frozen=True, slots=True)
class CustomerRfm:
    customer_ref: str
    last_purchase: date
    recency_days: int
    frequency: int
    monetary: Decimal
    r_score: int
    f_score: int
    m_score: int


@dataclass(frozen=True, slots=True)
class ScoreGroup:
    """Los clientes con una puntuación y el rango de la medida que la da."""
    score: int
    customers: int
    min: Decimal | int | None     # None si ningún cliente tiene esa puntuación.
    max: Decimal | int | None


@dataclass(frozen=True, slots=True)
class CurrencyRfm:
    currency: str
    available: bool
    reason: str | None                      # Por qué no está disponible.
    customers: int
    excluded_without_sale: int              # Solo anulaciones, devoluciones o descuentos.
    excluded_without_positive_value: int    # Con venta, pero ventas netas 0 o negativas.
    lines_without_customer: int
    net_sales_without_customer: Decimal
    recency: list[ScoreGroup]
    frequency: list[ScoreGroup]
    monetary: list[ScoreGroup]


@dataclass(frozen=True, slots=True)
class RfmSummary:
    timezone: str
    date_from: date
    date_to: date
    by_currency: list[CurrencyRfm]


def summary(session: Session, *, access: CompanyAccess, date_from: date,
            date_to: date) -> RfmSummary:
    """RFM de un periodo (ambas fechas incluidas), resumido por moneda.

    Una sola consulta: las líneas del periodo se recorren una vez para calcular
    las medidas de cada cliente, y todo lo demás sale de esas medidas.
    """
    tz, lines = _lines(session, access, date_from, date_to)
    measures = _measures(lines, date_to, tz).cte("measures")
    identified = measures.c.customer_ref.is_not(None)
    totals = (select(
        measures.c.currency,
        func.coalesce(func.sum(measures.c.lines).filter(~identified), 0).label("unidentified"),
        func.coalesce(func.sum(measures.c.monetary).filter(~identified), 0)
        .label("net_unidentified"),
        func.coalesce(func.sum(measures.c.sales_without_document).filter(identified), 0)
        .label("without_document"),
        func.count().filter(identified, measures.c.frequency == 0).label("without_sale"),
        func.count().filter(identified, measures.c.frequency > 0, measures.c.monetary <= 0)
        .label("not_positive"))
        .group_by(measures.c.currency).cte("totals"))
    scored = _scored(measures).cte("scored")
    groups = union_all(*(
        select(scored.c.currency, literal(name).label("dimension"), score.label("score"),
               func.count().label("customers"),
               cast(func.min(value), Numeric).label("low"),
               cast(func.max(value), Numeric).label("high"))
        .group_by(scored.c.currency, score)
        for name, score, value in (("recency", scored.c.r_score, scored.c.recency_days),
                                   ("frequency", scored.c.f_score, scored.c.frequency),
                                   ("monetary", scored.c.m_score, scored.c.monetary)))).cte("groups")
    rows = session.execute(
        select(totals, groups.c.dimension, groups.c.score, groups.c.customers, groups.c.low,
               groups.c.high)
        .outerjoin(groups, groups.c.currency == totals.c.currency)
        .order_by(totals.c.currency)).all()

    found: dict[tuple[str, str, int], ScoreGroup] = {}
    for row in rows:
        if row.dimension is not None:
            convert = Decimal if row.dimension == "monetary" else int
            found[(row.currency, row.dimension, row.score)] = ScoreGroup(
                row.score, row.customers, convert(row.low), convert(row.high))

    by_currency = []
    for row in {row.currency: row for row in rows}.values():
        without_document = int(row.without_document)
        available = not without_document
        reason = None if available else (
            f"{_sales(without_document)} de clientes identificados no "
            f"{'tiene' if without_document == 1 else 'tienen'} número de documento: no "
            "se pueden contar los pedidos de cada cliente de forma fiable")

        def dimension(name: str, currency: str = row.currency) -> list[ScoreGroup]:
            return [found.get((currency, name, score), ScoreGroup(score, 0, None, None))
                    if available else ScoreGroup(score, 0, None, None) for score in SCORES]

        recency, frequency, monetary = (dimension("recency"), dimension("frequency"),
                                        dimension("monetary"))
        by_currency.append(CurrencyRfm(
            currency=row.currency, available=available, reason=reason,
            customers=sum(g.customers for g in recency),
            excluded_without_sale=row.without_sale,
            excluded_without_positive_value=row.not_positive,
            lines_without_customer=int(row.unidentified),
            net_sales_without_customer=Decimal(row.net_unidentified),
            recency=recency, frequency=frequency, monetary=monetary))
    return RfmSummary(tz.key, date_from, date_to, by_currency)


def customers(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
              date_to: date, limit: int = 50, after: str | None = None) -> Page[CustomerRfm]:
    """Los clientes que entran en el RFM de una moneda, por orden de identificador.

    `after` es el `next_cursor` de la página anterior. Vacío si el RFM de esa
    moneda no está disponible (ver `summary`).
    """
    tz, lines = _lines(session, access, date_from, date_to, currency=currency)
    measures = _measures(lines, date_to, tz).cte("measures")
    scored = _scored(measures).subquery("scored")
    unavailable = (select(measures.c.customer_ref)
                   .where(measures.c.customer_ref.is_not(None),
                          measures.c.sales_without_document > 0).exists())
    query = (select(scored).where(~unavailable)
             .order_by(scored.c.customer_ref).limit(limit + 1))
    if after is not None:
        values = decode_cursor(after, f"rfm-customers:{currency}")
        if len(values) != 1 or not isinstance(values[0], str):
            raise InvalidCursor()
        query = query.where(scored.c.customer_ref > values[0])
    rows = session.execute(query).all()
    more, rows = len(rows) > limit, rows[:limit]
    items = [CustomerRfm(customer_ref=row.customer_ref, last_purchase=row.last_purchase,
                         recency_days=row.recency_days, frequency=row.frequency,
                         monetary=row.monetary, r_score=row.r_score, f_score=row.f_score,
                         m_score=row.m_score)
             for row in rows]
    return Page(items=items, next_cursor=encode_cursor(
        f"rfm-customers:{currency}", [items[-1].customer_ref]) if more else None)


# --- Consultas ------------------------------------------------------------------

def _lines(session: Session, access: CompanyAccess, date_from: date, date_to: date, *,
           currency: str | None = None):
    """Las líneas de ventas netas (D1) confirmadas del periodo, como subconsulta."""
    access.require(Permission.VIEW)
    if date_to < date_from:
        raise ValueError(f"el final del periodo ({date_to:%d/%m/%Y}) es anterior a su inicio "
                         f"({date_from:%d/%m/%Y})")
    tz = ZoneInfo(session.get(Company, access.company_id).timezone)
    start = datetime.combine(date_from, time.min, tzinfo=tz)
    end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=tz)
    query = (select(SalesLine.customer_ref, SalesLine.document_id, SalesLine.line_type,
                    SalesLine.amount, SalesLine.currency, SalesLine.transaction_date)
             .join(ImportBatch, (ImportBatch.id == SalesLine.import_batch_id)
                   & (ImportBatch.company_id == SalesLine.company_id))
             .where(SalesLine.company_id == access.company_id,
                    ImportBatch.status == BatchStatus.CONFIRMED,
                    SalesLine.line_type.in_(NET_SALES_TYPES),
                    SalesLine.transaction_date >= start, SalesLine.transaction_date < end))
    if currency is not None:
        query = query.where(SalesLine.currency == currency)
    return tz, query.subquery("lines")


def _measures(lines, date_to: date, tz: ZoneInfo):
    """Una fila por cliente y moneda, con sus tres medidas.

    Las líneas sin cliente forman su propia fila, con el cliente vacío: de ahí
    salen cuántas son y sus ventas netas.
    """
    is_sale = lines.c.line_type == LineType.SALE
    last_sale = cast(func.max(lines.c.transaction_date).filter(is_sale)
                     .op("AT TIME ZONE")(tz.key), Date)
    return (select(lines.c.currency, lines.c.customer_ref,
                   func.count().label("lines"),
                   last_sale.label("last_purchase"),
                   (literal(date_to, Date) - last_sale).label("recency_days"),
                   func.count(lines.c.document_id.distinct()).filter(is_sale).label("frequency"),
                   func.sum(lines.c.amount).label("monetary"),
                   func.count().filter(is_sale, lines.c.document_id.is_(None))
                   .label("sales_without_document"))
            .group_by(lines.c.currency, lines.c.customer_ref))


def _scored(measures):
    """Los clientes que entran (identificados, con venta y valor positivo), puntuados.

    rank() − 1 es el número de clientes con un valor estrictamente menor en el
    orden dado: el p de la fórmula.
    """
    included = (select(measures.c.currency, measures.c.customer_ref, measures.c.last_purchase,
                       measures.c.recency_days, measures.c.frequency, measures.c.monetary)
                .where(measures.c.customer_ref.is_not(None), measures.c.frequency > 0,
                       measures.c.monetary > 0)
                .subquery("included"))
    n = func.count().over(partition_by=included.c.currency)

    def score(order_by):
        worse = func.rank().over(partition_by=included.c.currency, order_by=order_by) - 1
        return 1 + (5 * worse) // n     # División entera: los dos son enteros no negativos.

    return select(
        included,
        score(included.c.recency_days.desc()).label("r_score"),
        score(included.c.frequency.asc()).label("f_score"),
        score(included.c.monetary.asc()).label("m_score"),
    )


def _sales(count: int) -> str:
    return "1 venta" if count == 1 else f"{count} ventas"
