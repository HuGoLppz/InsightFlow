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
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Date, Numeric, cast, func, literal, select, union_all
from sqlalchemy.orm import Session

from app.i18n import N_, _, _n, number, texts
from app.models import BatchStatus, Company, ImportBatch, SalesLine
from app.services.access import CompanyAccess, Permission
from app.services.imports.canonical import LineType
from app.services.indicators import NET_SALES_TYPES, check_period
from app.services.pagination import InvalidCursor, Page, decode_cursor, encode_cursor
from app.services.places import EVERYWHERE, Place

SCORES = (1, 2, 3, 4, 5)

# D29: porcentaje mínimo de las ventas netas con cliente para calcular el RFM, y
# por debajo del cual se avisa.
MIN_COVERAGE = 50
WARN_COVERAGE = 80
# D43: la cobertura pasa del 100 % cuando las ventas netas sin cliente son negativas.
COVERAGE_OVER_100 = N_("pasa del 100 % porque las líneas sin cliente restan más de lo que suman: "
                     "tienen más anulaciones, devoluciones o descuentos que ventas. Por eso lo "
                     "vendido a clientes identificados supera el total de ventas netas")

DEFINITIONS = texts({
    "recency": "Días desde el día de la última venta del cliente hasta el último día del "
               "periodo. 0 si compró ese día.",
    "frequency": "Pedidos del cliente: documentos distintos con al menos una línea de venta.",
    "monetary": "Ventas netas del cliente: ventas + anulaciones + devoluciones + descuentos.",
    "score": "De 1 a 5 por quintiles entre los clientes del periodo y la moneda: "
             "1 + ⌊5 × p / n⌋, con p los clientes con un valor peor y n los clientes. "
             "Los empates tienen la misma puntuación. 5 es lo mejor: más reciente, más pedidos, "
             "más valor.",
    "customers": "Clientes identificados con alguna venta en el periodo y ventas netas "
                 "positivas.",
    "coverage": "Ventas netas con cliente identificado / ventas netas del periodo × 100. "
                "Con menos del {min_coverage} % el RFM no está disponible; con menos del "
                "{warn_coverage} %, se avisa.",
}, min_coverage=MIN_COVERAGE, warn_coverage=WARN_COVERAGE)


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
    # Cobertura (D29). El porcentaje de ventas es None si las ventas netas son 0 o negativas.
    net_sales_with_customer_pct: Decimal | None
    lines_with_customer_pct: Decimal
    coverage_warning: str | None
    coverage_note: str | None               # Por qué pasa del 100 % (D43).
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


def summary(session: Session, *, access: CompanyAccess, date_from: date, date_to: date,
            place: Place = EVERYWHERE) -> RfmSummary:
    """RFM de un periodo (ambas fechas incluidas), resumido por moneda.

    Una sola consulta: las líneas del periodo se recorren una vez para calcular
    las medidas de cada cliente, y todo lo demás sale de esas medidas.
    """
    tz, lines = _lines(session, access, date_from, date_to, place)
    measures = _measures(lines, date_to, tz).cte("measures")
    identified = measures.c.customer_ref.is_not(None)
    totals = (select(
        measures.c.currency,
        func.coalesce(func.sum(measures.c.lines).filter(~identified), 0).label("unidentified"),
        func.coalesce(func.sum(measures.c.monetary).filter(~identified), 0)
        .label("net_unidentified"),
        func.coalesce(func.sum(measures.c.sales_without_document).filter(identified), 0)
        .label("without_document"),
        func.sum(measures.c.lines).label("all_lines"),
        func.sum(measures.c.monetary).label("net"),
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
        net, net_unidentified = Decimal(row.net), Decimal(row.net_unidentified)
        net_pct = _pct(net - net_unidentified, net) if net > 0 else None
        reasons = []
        if net <= 0:
            reasons.append(_("las ventas netas del periodo son 0 o negativas: no se puede medir "
                             "qué parte tiene cliente identificado"))
        elif (net - net_unidentified) * 100 < MIN_COVERAGE * net:
            reasons.append(_("solo el {percent} % de las ventas netas tiene cliente "
                             "identificado; hace falta al menos el {minimum} % para que los "
                             "grupos representen a la empresa", percent=_es(net_pct),
                             minimum=MIN_COVERAGE))
        without_document = int(row.without_document)
        if without_document:
            reasons.append(_n(
                "{n} venta de clientes identificados no tiene número de documento: no "
                "se pueden contar los pedidos de cada cliente de forma fiable",
                "{n} ventas de clientes identificados no tienen número de documento: no "
                "se pueden contar los pedidos de cada cliente de forma fiable",
                without_document, n=without_document))
        available = not reasons
        reason = "; ".join(reasons) or None
        warning = None
        if available and (net - net_unidentified) * 100 < WARN_COVERAGE * net:
            warning = _("solo el {percent} % de las ventas netas tiene cliente "
                        "identificado: los grupos describen esa parte de las ventas, no todas",
                        percent=_es(net_pct))

        # D43: si lo que no tiene cliente resta, lo identificado supera el total.
        note = _(COVERAGE_OVER_100) if net > 0 and net_unidentified < 0 else None

        def dimension(name: str, currency: str = row.currency) -> list[ScoreGroup]:
            return [found.get((currency, name, score), ScoreGroup(score, 0, None, None))
                    if available else ScoreGroup(score, 0, None, None) for score in SCORES]

        recency, frequency, monetary = (dimension("recency"), dimension("frequency"),
                                        dimension("monetary"))
        by_currency.append(CurrencyRfm(
            currency=row.currency, available=available, reason=reason,
            customers=sum(g.customers for g in recency),
            net_sales_with_customer_pct=net_pct,
            lines_with_customer_pct=_pct(Decimal(row.all_lines - row.unidentified),
                                         Decimal(row.all_lines)),
            coverage_warning=warning,
            coverage_note=note,
            excluded_without_sale=row.without_sale,
            excluded_without_positive_value=row.not_positive,
            lines_without_customer=int(row.unidentified),
            net_sales_without_customer=Decimal(row.net_unidentified),
            recency=recency, frequency=frequency, monetary=monetary))
    return RfmSummary(tz.key, date_from, date_to, by_currency)


def currency_block(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
                   date_to: date, place: Place = EVERYWHERE) -> CurrencyRfm | None:
    """El resumen de una sola moneda; None si no tiene ventas confirmadas en el periodo."""
    result = summary(session, access=access, date_from=date_from, date_to=date_to, place=place)
    return next((b for b in result.by_currency if b.currency == currency), None)


def no_sales_reason(currency: str) -> str:
    return _("no hay ventas confirmadas en {currency} en el periodo", currency=currency)


def customers(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
              date_to: date, limit: int | None = 50, after: str | None = None,
              place: Place = EVERYWHERE) -> Page[CustomerRfm]:
    """Los clientes que entran en el RFM de una moneda, por orden de identificador.

    `after` es el `next_cursor` de la página anterior; sin `limit`, todos de una vez.
    Vacío si el RFM de esa
    moneda no está disponible (ver `summary`): sin documento o con poca cobertura.
    """
    tz, lines = _lines(session, access, date_from, date_to, place, currency=currency)
    measures = _measures(lines, date_to, tz).cte("measures")
    scored = _scored(measures).subquery("scored")
    without_document = (select(measures.c.customer_ref)
                        .where(measures.c.customer_ref.is_not(None),
                               measures.c.sales_without_document > 0).exists())
    identified_net = func.coalesce(
        func.sum(measures.c.monetary).filter(measures.c.customer_ref.is_not(None)), 0)
    covered = select((func.sum(measures.c.monetary) > 0)
                     & (identified_net * 100 >= MIN_COVERAGE * func.sum(measures.c.monetary))
                     ).scalar_subquery()
    query = (select(scored).where(~without_document, covered)
             .order_by(scored.c.customer_ref))
    if limit is not None:
        query = query.limit(limit + 1)
    if after is not None:
        values = decode_cursor(after, f"rfm-customers:{currency}")
        if len(values) != 1 or not isinstance(values[0], str):
            raise InvalidCursor()
        query = query.where(scored.c.customer_ref > values[0])
    rows = session.execute(query).all()
    more = limit is not None and len(rows) > limit
    rows = rows if limit is None else rows[:limit]
    items = [CustomerRfm(customer_ref=row.customer_ref, last_purchase=row.last_purchase,
                         recency_days=row.recency_days, frequency=row.frequency,
                         monetary=row.monetary, r_score=row.r_score, f_score=row.f_score,
                         m_score=row.m_score)
             for row in rows]
    return Page(items=items, next_cursor=encode_cursor(
        f"rfm-customers:{currency}", [items[-1].customer_ref]) if more else None)


# --- Consultas ------------------------------------------------------------------

def net_sales_by_customer(session: Session, *, access: CompanyAccess, currency: str,
                          date_from: date, date_to: date,
                          place: Place = EVERYWHERE) -> dict[str, tuple[Decimal, int]]:
    """Ventas netas y pedidos de cada cliente identificado, entre o no en el RFM (D120)."""
    tz, lines = _lines(session, access, date_from, date_to, place, currency=currency)
    measures = _measures(lines, date_to, tz).subquery("measures")
    return {ref: (net, orders) for ref, net, orders in session.execute(
        select(measures.c.customer_ref, measures.c.monetary, measures.c.frequency)
        .where(measures.c.customer_ref.is_not(None)))}


def _lines(session: Session, access: CompanyAccess, date_from: date, date_to: date,
           place: Place, *, currency: str | None = None):
    """Las líneas de ventas netas (D1) confirmadas del periodo, como subconsulta."""
    access.require(Permission.VIEW)
    check_period(date_from, date_to)
    tz = ZoneInfo(session.get(Company, access.company_id).timezone)
    start = datetime.combine(date_from, time.min, tzinfo=tz)
    end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=tz)
    query = place.limit(
             select(SalesLine.customer_ref, SalesLine.document_id, SalesLine.line_type,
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


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    return (part * 100 / whole).quantize(Decimal("0.1"), ROUND_HALF_UP)


def _es(value: Decimal) -> str:
    return number(value, max(0, -value.as_tuple().exponent))
