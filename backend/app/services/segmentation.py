"""Segmentación de clientes con K-Means (InsightFlow.md §7.5, D30).

Parte de los clientes que entran en el RFM (D28 y D29) de un periodo y una
moneda, y de sus tres medidas:

1. Preparación: log(1 + recencia), log(frecuencia) y log(valor), y después
   cada variable con media 0 y desviación típica 1. El logaritmo reduce el peso
   de los clientes extremos; estandarizar da el mismo peso a las tres.
2. Evaluación: de 2 a 8 grupos, la inercia (codo), la silueta media y la
   estabilidad entre semillas (índice de Rand ajustado). El número de grupos lo
   elige el usuario a la vista de estos resultados.
3. Grupos: 4 por defecto (D31). Cada grupo se describe con lo observado
   (mediana, mínimo y máximo de cada medida, sus ventas netas y su silueta) y
   se compara con todos los clientes, sin nombres comerciales. Se numeran por su
   valor mediano, de menor a mayor, para que el mismo cálculo dé siempre los
   mismos números, y se llaman por lo que los distingue (D128). Cada cliente lleva el número de su grupo.

Todo es reproducible: las semillas son fijas.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import StrEnum

import numpy as np
from pydantic import TypeAdapter
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_samples
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from app.i18n import _, number, texts
from app.services import rfm, saved_results
from app.services.access import CompanyAccess
from app.services.compare import Compare, Compared, compared
from app.services.indicators import OtherPeriod
from app.services.pagination import Direction, InvalidCursor, Page, decode_cursor, encode_cursor
from app.services.places import EVERYWHERE, Place
from app.services.rfm import CurrencyRfm, CustomerRfm

GROUP_COUNTS = range(2, 9)
# Desde cuánto se dice que un grupo se distingue de todos los clientes juntos (D128, D132).
CLEARLY_MORE = Decimal("1.5")       # Vez y media; y al revés, dos tercios.
MIN_DAYS_APART = 7                  # Además, para la última compra.

DEFINITIONS = texts({
    "variables": "Recencia, pedidos y ventas netas del RFM, con logaritmo y cada una con "
                 "media 0 y desviación típica 1, para que las tres pesen lo mismo.",
    "groups": "4 grupos de K-Means, ordenados por sus ventas netas medianas por cliente. Cada uno "
              "se llama por lo que lo distingue: sus medianas son al menos vez y media las de todos "
              "los clientes, o menos de dos tercios; en la última compra, además, con al menos "
              "{days} días de diferencia.",
    "silhouette": "De −1 a 1: cuánto más cerca está cada cliente de su grupo que del grupo "
                  "vecino. Cuanto más alta, más separados están los grupos.",
    "stability": "De 0 a 1: cuánto se parecen los grupos al repetir el cálculo con otros puntos "
                 "de partida (índice de Rand ajustado). 1 = los mismos grupos.",
}, days=MIN_DAYS_APART)
# D31: el número de grupos elegido.
GROUPS = 4
# La primera da los grupos; las demás solo sirven para medir la estabilidad.
SEEDS = (0, 1, 2, 3, 4)
# Cada semilla prueba varios puntos de partida y se queda con el de menos inercia.
N_INIT = 10
# Por encima, la silueta se estima con una muestra: su coste crece con n².
SILHOUETTE_SAMPLE = 10_000


@dataclass(frozen=True, slots=True)
class GroupCountEvaluation:
    k: int
    inertia: float       # Suma de distancias al cuadrado a su centro: baja siempre con más grupos.
    silhouette: float    # De −1 a 1: cuánto más cerca está cada cliente de su grupo que del siguiente.
    stability: float     # Índice de Rand ajustado medio frente a otras semillas: 1 = mismos grupos.


@dataclass(frozen=True, slots=True)
class Spread:
    median: Decimal
    min: Decimal
    max: Decimal


@dataclass(frozen=True, slots=True)
class Group:
    number: int          # 1 es el de menos valor mediano.
    customers: int
    share: Decimal       # % de los clientes, con un decimal.
    recency: Spread      # Días.
    frequency: Spread    # Pedidos.
    monetary: Spread     # Ventas netas.
    net_sales: Decimal          # Ventas netas de todos sus clientes.
    net_sales_share: Decimal    # % de las ventas netas de los clientes segmentados.
    silhouette: float | None    # Media de sus clientes; None si ninguno entró en la muestra.


@dataclass(frozen=True, slots=True)
class Segmentation:
    k: int
    customers: int
    silhouette: float
    stability: float
    overall: Group              # Todos los clientes juntos, para comparar cada grupo.
    groups: list[Group]
    assignments: dict[str, int]     # Cliente → número de grupo.


def load_customers(session: Session, *, access: CompanyAccess, currency: str,
                   date_from: date, date_to: date, page_size: int | None = None,
                   place: Place = EVERYWHERE) -> list[CustomerRfm]:
    """Todos los clientes del RFM de un periodo y una moneda.

    Sin `page_size`, en una sola consulta; con él, recorriendo sus páginas.
    """
    customers: list[CustomerRfm] = []
    cursor = None
    while True:
        page = rfm.customers(session, access=access, currency=currency, date_from=date_from,
                             date_to=date_to, limit=page_size, after=cursor, place=place)
        customers.extend(page.items)
        if page.next_cursor is None:
            return customers
        cursor = page.next_cursor


def prepare(customers: Sequence[CustomerRfm]) -> np.ndarray:
    """Las variables de K-Means: una fila por cliente y tres columnas (D30)."""
    raw = np.array([[np.log1p(c.recency_days), np.log(c.frequency), np.log(float(c.monetary))]
                    for c in customers], dtype=float)
    # Con desviación 0, StandardScaler divide entre 1: la variable queda a 0.
    return StandardScaler().fit_transform(raw)


def evaluate(features: np.ndarray) -> list[GroupCountEvaluation]:
    """Inercia, silueta y estabilidad de cada número de grupos posible, de 2 a 8."""
    n = len(features)
    if n < 3:
        raise ValueError(_("hacen falta al menos 3 clientes para segmentar; hay {n}", n=n))
    return [_fit(features, k).evaluation for k in GROUP_COUNTS if k < n]


class TooAlike(ValueError):
    """Hay clientes suficientes, pero compran casi igual: K-Means daría menos grupos."""

    def __init__(self, k: int) -> None:
        super().__init__(_("los clientes del periodo son demasiado parecidos para formar {k} grupos: "
                           "hacen falta al menos {k} con recencia, pedidos o ventas netas distintos", k=k))


def describe(customers: Sequence[CustomerRfm], k: int = GROUPS) -> Segmentation:
    """Los k grupos de los clientes, descritos y evaluados (tarea 5.4, D31).

    Cada grupo se describe con lo observado y se compara con todos los clientes;
    `assignments` dice en qué grupo está cada cliente, para poder consultar las
    medidas que lo explican. TooAlike si no hay k clientes distintos entre sí.
    """
    n = len(customers)
    if not 2 <= k < n:
        raise ValueError(_("con {n} clientes, el número de grupos tiene que estar entre 2 y "
                           "{most}; se pidieron {k}", n=n, most=n - 1, k=k))
    features = prepare(customers)
    if len(np.unique(features, axis=0)) < k:
        raise TooAlike(k)
    fit = _fit(features, k)
    total_net = sum((c.monetary for c in customers), Decimal(0))
    groups = []
    for label in range(k):
        members = [c for c, own in zip(customers, fit.labels) if own == label]
        sampled = [s for i, s in zip(fit.sample, fit.silhouettes) if fit.labels[i] == label]
        groups.append((label, _describe(members, n, total_net,
                                        round(float(np.mean(sampled)), 6) if sampled else None)))
    groups.sort(key=lambda item: (item[1].monetary.median, item[1].frequency.median,
                                  -item[1].recency.median))
    number = {label: position for position, (label, _) in enumerate(groups, start=1)}
    return Segmentation(
        k=k, customers=n, silhouette=fit.evaluation.silhouette,
        stability=fit.evaluation.stability,
        overall=_describe(list(customers), n, total_net, fit.evaluation.silhouette),
        groups=[replace(group, number=number[label]) for label, group in groups],
        assignments={c.customer_ref: number[label] for c, label in zip(customers, fit.labels)})


def segment(customers: Sequence[CustomerRfm], k: int) -> list[Group]:
    """Los k grupos de los clientes, descritos con lo observado y numerados por valor."""
    return describe(customers, k).groups


@dataclass(frozen=True, slots=True)
class _Fit:
    evaluation: GroupCountEvaluation
    labels: np.ndarray
    sample: np.ndarray          # Índices de los clientes con los que se mide la silueta.
    silhouettes: np.ndarray     # La silueta de cada uno de ellos.


def _fit(features: np.ndarray, k: int) -> _Fit:
    n = len(features)
    runs = [_kmeans(features, k, seed) for seed in SEEDS]
    labels = runs[0].labels_
    # La misma muestra que tomaría silhouette_score(sample_size=…, random_state=SEEDS[0]).
    sample = np.random.RandomState(SEEDS[0]).permutation(n)[:min(n, SILHOUETTE_SAMPLE)]
    silhouettes = silhouette_samples(features[sample], labels[sample])
    return _Fit(
        evaluation=GroupCountEvaluation(
            k=k,
            inertia=round(float(runs[0].inertia_), 6),
            silhouette=round(float(np.mean(silhouettes)), 6),
            stability=round(float(np.mean([adjusted_rand_score(labels, other.labels_)
                                            for other in runs[1:]])), 6)),
        labels=labels, sample=sample, silhouettes=silhouettes)


def _kmeans(features: np.ndarray, k: int, seed: int) -> KMeans:
    return KMeans(n_clusters=k, n_init=N_INIT, random_state=seed).fit(features)


def _describe(members: list[CustomerRfm], total: int, total_net: Decimal,
              silhouette: float | None) -> Group:
    def spread(values: list, places: str) -> Spread:
        values = [Decimal(v) for v in values]
        median = Decimal(statistics.median(values)).quantize(Decimal(places), ROUND_HALF_UP)
        return Spread(median, min(values), max(values))

    net = sum((c.monetary for c in members), Decimal(0))
    return Group(
        number=0, customers=len(members),
        share=_pct(Decimal(len(members)), Decimal(total)),
        recency=spread([c.recency_days for c in members], "0.1"),
        frequency=spread([c.frequency for c in members], "0.1"),
        monetary=spread([c.monetary for c in members], "0.01"),
        net_sales=net, net_sales_share=_pct(net, total_net), silhouette=silhouette)


def group_names(result: Segmentation, currency: str) -> dict[int, str]:
    """Cómo se llama cada grupo: en qué se distinguen sus medianas de las de todos (D128).
    Si dos salieran iguales, llevan además lo que gasta cada uno."""
    names = {g.number: _group_name(g, result.overall) for g in result.groups}
    repeated = {name for name in names.values() if list(names.values()).count(name) > 1}
    return {g.number: names[g.number] if names[g.number] not in repeated else _(
        "{name} (unos {amount} {currency} cada uno)", name=names[g.number],
        amount=number(g.monetary.median.quantize(Decimal(1), ROUND_HALF_UP)), currency=currency)
        for g in result.groups}


def _group_name(group: Group, overall: Group) -> str:
    def step(own: Decimal, everyone: Decimal) -> int:
        if own > everyone and own >= everyone * CLEARLY_MORE:
            return 1
        return -1 if own * CLEARLY_MORE < everyone else 0

    parts = []
    orders = step(group.frequency.median, overall.frequency.median)
    if group.frequency.median == 1:
        parts.append(_("compran una vez"))
    elif orders:
        parts.append(_("compran a menudo") if orders > 0 else _("compran menos veces"))
    spend = step(group.monetary.median, overall.monetary.median)
    if spend:
        parts.append(_("gastan más") if spend > 0 else _("gastan menos"))
    days = step(group.recency.median, overall.recency.median)
    if days and abs(group.recency.median - overall.recency.median) >= MIN_DAYS_APART:
        parts.append(_("llevan más tiempo sin venir") if days > 0 else _("han comprado hace poco"))
    if not parts:
        return _("Compran como la mayoría")
    *first, last = parts
    name = _("{first} y {last}", first=", ".join(first), last=last) if first else last
    return name[0].upper() + name[1:]


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    return (part * 100 / whole).quantize(Decimal("0.1"), ROUND_HALF_UP)


# --- Segmentos al pedirlos (tarea 5.5, D32) ----------------------------------------

@dataclass(frozen=True, slots=True)
class SegmentsResult:
    currency: str
    available: bool
    reason: str | None                  # Por qué no hay segmentos.
    segmentation: Segmentation | None
    limitations: list[tuple[str, str]]  # (título, texto), escritas a partir de los datos.


@dataclass(frozen=True, slots=True)
class SegmentedCustomer:
    customer_ref: str
    last_purchase: date | None      # Hasta las puntuaciones, None si no entra en el RFM: al
    recency_days: int | None        # comparar también sale quien solo compró en el otro periodo.
    frequency: int
    monetary: Decimal
    r_score: int | None
    f_score: int | None
    m_score: int | None
    segment: int | None     # None si no hay segmentos: pocos clientes, o casi iguales.
    compared: Compared | None = None        # Con otro periodo, si se pide (D120).


class CustomerOrder(StrEnum):
    """Orden de la lista de clientes (D52, T55). Los empates van por identificador."""
    NET_SALES = "net_sales"             # De más a menos.
    ORDERS = "orders"                   # De más a menos.
    LAST_PURCHASE = "last_purchase"     # La más reciente primero.
    CUSTOMER = "customer"               # Por identificador.
    RECENCY = "recency"                 # Días desde la última compra.
    R = "r"
    F = "f"
    M = "m"
    SEGMENT = "segment"
    CHANGE = "change"                   # La diferencia con el otro periodo (D120).


# La cifra de cada orden; las puntuaciones altas, primero. Sin elegir sentido, todas de más a
# menos salvo el identificador, los días y el número de segmento.
_SORT_VALUES = {
    CustomerOrder.NET_SALES: lambda c: c.monetary,
    CustomerOrder.ORDERS: lambda c: c.frequency,
    CustomerOrder.LAST_PURCHASE: lambda c: None if c.recency_days is None else -c.recency_days,
    CustomerOrder.CUSTOMER: lambda c: c.customer_ref,
    CustomerOrder.RECENCY: lambda c: c.recency_days,
    CustomerOrder.R: lambda c: c.r_score,
    CustomerOrder.F: lambda c: c.f_score,
    CustomerOrder.M: lambda c: c.m_score,
    CustomerOrder.SEGMENT: lambda c: getattr(c, "segment", None),
    CustomerOrder.CHANGE: lambda c: c.compared.change,
}
_ASCENDING = (CustomerOrder.CUSTOMER, CustomerOrder.RECENCY, CustomerOrder.SEGMENT)


def _direction(order: CustomerOrder, direction: Direction | None) -> Direction:
    return direction or (Direction.ASC if order in _ASCENDING else Direction.DESC)


def _sorted_customers(customers: list, order: CustomerOrder, direction: Direction) -> list:
    """Por la cifra elegida y, en los empates, por identificador; sin cifra, al final."""
    value = _SORT_VALUES[order]
    # Dos ordenaciones estables: primero el desempate y después la cifra.
    by_ref = sorted(customers, key=lambda c: c.customer_ref)
    with_value = sorted((c for c in by_ref if value(c) is not None), key=value,
                        reverse=direction is Direction.DESC)
    return with_value + [c for c in by_ref if value(c) is None]


def _after(customers: list, cursor: str, kind: str, order: CustomerOrder,
           direction: Direction) -> list:
    """Los que van después de la última fila de la página anterior."""
    values = decode_cursor(cursor, kind)
    if (len(values) != 2 or not isinstance(values[1], str)
            or not (values[0] is None or isinstance(values[0], str))):
        raise InvalidCursor()
    last, last_ref = values
    if last is not None and order is not CustomerOrder.CUSTOMER:
        try:
            last = Decimal(last)
        except InvalidOperation:
            raise InvalidCursor() from None
        if not last.is_finite():
            raise InvalidCursor()
    value = _SORT_VALUES[order]

    def follows(customer) -> bool:
        current = value(customer)
        if current is None or last is None:
            return current is None and (last is not None or customer.customer_ref > last_ref)
        if current == last:
            return customer.customer_ref > last_ref
        return (current > last) is (direction is Direction.ASC)

    return [c for c in customers if follows(c)]


def segments(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
             date_to: date, place: Place = EVERYWHERE) -> SegmentsResult:
    """Los segmentos (D31) de los clientes del RFM de un periodo y una moneda (D32)."""
    block = rfm.currency_block(session, access=access, currency=currency, date_from=date_from,
                               date_to=date_to, place=place)
    if block is None:
        return SegmentsResult(currency, False, rfm.no_sales_reason(currency), None, [])
    if not block.available:
        return SegmentsResult(currency, False, block.reason, None, [])
    result = _described(session, access, currency, date_from, date_to, place)
    if isinstance(result, str):
        return SegmentsResult(currency, False, result, None, [])
    return SegmentsResult(currency, True, None, result, limitations(block, result))


def segment_customers(session: Session, *, access: CompanyAccess, currency: str,
                      date_from: date, date_to: date, segment: int | None = None,
                      order: CustomerOrder = CustomerOrder.NET_SALES, limit: int = 100,
                      after: str | None = None, place: Place = EVERYWHERE,
                      direction: Direction | None = None,
                      compare: Compare | None = None) -> Page[SegmentedCustomer]:
    """Los clientes del RFM con su segmento, en el orden pedido (D52) y por páginas.

    Con `segment`, solo los de ese segmento. Sin segmentos (menos de 5 clientes, o casi
    iguales), los clientes llevan el segmento vacío. Vacía si el RFM no está disponible.
    Con `compare`, cada uno lleva sus ventas netas del otro periodo y, si no se pide un segmento,
    se añaden los que compraron en él y ahora no entran en el RFM (D120).
    """
    if segment is not None and not 1 <= segment <= GROUPS:
        raise ValueError(_("el segmento tiene que estar entre 1 y {groups}", groups=GROUPS))
    other = compare.period(session, access, date_from, date_to) if compare else None
    comparing = other is not None and other.date_from is not None
    if order is CustomerOrder.CHANGE and not comparing:
        order = CustomerOrder.NET_SALES
    direction = _direction(order, direction)
    kind = f"segment-customers:{currency}:{segment or 'all'}:{order.value}:{direction.value}:{compare}"
    customers = load_customers(session, access=access, currency=currency, date_from=date_from,
                               date_to=date_to, place=place)
    described = _described(session, access, currency, date_from, date_to, place) if customers else ""
    assignments = {} if isinstance(described, str) else described.assignments
    chosen = [SegmentedCustomer(c.customer_ref, c.last_purchase, c.recency_days, c.frequency,
                                c.monetary, c.r_score, c.f_score, c.m_score,
                                assignments.get(c.customer_ref))
              for c in customers
              if segment is None or assignments.get(c.customer_ref) == segment]
    if comparing and customers:
        chosen = _with_other_period(session, access, currency, (date_from, date_to), other, place,
                                    chosen, {c.customer_ref for c in customers}, segment is None)
    chosen = _sorted_customers(chosen, order, direction)
    if after is not None:
        chosen = _after(chosen, after, kind, order, direction)
    items = chosen[:limit]
    if len(chosen) <= limit:
        return Page(items=items, next_cursor=None)
    value = _SORT_VALUES[order](items[-1])
    return Page(items=items, next_cursor=encode_cursor(
        kind, [None if value is None else str(value), items[-1].customer_ref]))


def segment_names(session: Session, *, access: CompanyAccess, currency: str, date_from: date,
                  date_to: date, place: Place = EVERYWHERE) -> dict[int, str]:
    """Cómo se llama cada segmento (D128); vacío si no los hay."""
    described = _described(session, access, currency, date_from, date_to, place)
    return {} if isinstance(described, str) else group_names(described, currency)


def _with_other_period(session: Session, access: CompanyAccess, currency: str,
                       period: tuple[date, date], other: OtherPeriod, place: Place,
                       chosen: list[SegmentedCustomer], in_rfm: set[str],
                       everyone: bool) -> list[SegmentedCustomer]:
    before = rfm.net_sales_by_customer(session, access=access, currency=currency, place=place,
                                       date_from=other.date_from, date_to=other.date_to)
    zero = Decimal("0")
    result = [replace(c, compared=compared(c.monetary, before.get(c.customer_ref, (zero, 0))[0]))
              for c in chosen]
    gone = before.keys() - in_rfm if everyone else ()
    if gone:
        now = rfm.net_sales_by_customer(session, access=access, currency=currency, place=place,
                                        date_from=period[0], date_to=period[1])
        for ref in gone:
            net, orders = now.get(ref, (zero, 0))
            result.append(SegmentedCustomer(ref, None, None, orders, net, None, None, None, None,
                                            compared(net, before[ref][0])))
    return result


def customer_segment(session: Session, *, access: CompanyAccess, customer: str, currency: str,
                     date_from: date, date_to: date, place: Place = EVERYWHERE
                     ) -> tuple[SegmentedCustomer | None, str | None, str | None]:
    """La fila de un cliente en `segment_customers`, cómo se llama su grupo (D128) y por qué falta
    ella o su segmento (D73)."""
    period = {"access": access, "currency": currency, "date_from": date_from, "date_to": date_to,
              "place": place}
    customers = load_customers(session, **period)
    found = next((c for c in customers if c.customer_ref == customer), None)
    if found is None:
        block = rfm.currency_block(session, **period)
        if block is None:
            return None, None, rfm.no_sales_reason(currency)
        return None, None, block.reason or _("el cliente no tiene ninguna venta en el periodo, o sus "
                                             "ventas netas son 0 o negativas")
    described = _described(session, access, currency, date_from, date_to, place)
    if isinstance(described, str):
        segment, name, reason = None, None, described
    else:
        # Solo falta si se ha confirmado o revertido una carga desde que se leyó al cliente.
        segment = described.assignments.get(customer)
        name = group_names(described, currency).get(segment)
        reason = None if segment else _("los datos acaban de cambiar: vuelve a abrir la ficha")
    return (SegmentedCustomer(found.customer_ref, found.last_purchase, found.recency_days,
                              found.frequency, found.monetary, found.r_score, found.f_score,
                              found.m_score, segment), name, reason)


def _too_few(customers: int) -> str:
    return _("hacen falta al menos {minimum} clientes para formar {groups} grupos; en el "
             "periodo hay {customers}", minimum=GROUPS + 1, groups=GROUPS, customers=customers)


_DESCRIBED = TypeAdapter(Segmentation | str)


def _described(session: Session, access: CompanyAccess, currency: str, date_from: date,
               date_to: date, place: Place) -> Segmentation | str:
    """`describe`, guardado (D68), o por qué no hay segmentos. Es lo más lento, y lo comparten
    los segmentos y cada página, orden y segmento de la lista de clientes."""
    def calculate() -> str:
        # Aquí dentro y no antes: si una carga se confirma mientras tanto, `saved_results` lo
        # ve y no guarda los grupos de los datos anteriores como si fueran los de ahora.
        customers = load_customers(session, access=access, currency=currency,
                                   date_from=date_from, date_to=date_to, place=place)
        if len(customers) <= GROUPS:
            result: Segmentation | str = _too_few(len(customers))
        else:
            try:
                result = describe(customers)
            except TooAlike as exc:
                result = str(exc)
        return _DESCRIBED.dump_json(result).decode()

    request = repr(("segmentation", currency, date_from, date_to, place))
    return _DESCRIBED.validate_json(saved_results.get(session, access, request, calculate))


def limitations(block: CurrencyRfm, result: Segmentation) -> list[tuple[str, str]]:
    """Lo que hay que saber para leer los segmentos, a partir de los datos (§7.5)."""
    groups = [g for g in result.groups if g.silhouette is not None]
    structure = [_("La silueta media es {silhouette}.", silhouette=_es(result.silhouette, 3)),
                 _structure(result.silhouette)]
    if groups:
        weakest = min(groups, key=lambda g: g.silhouette)
        structure.append(_("El grupo más difuso es «{name}» (silueta {silhouette}): sus clientes "
                           "están más cerca de los grupos vecinos que los de los demás.",
                           name=group_names(result, block.currency)[weakest.number], silhouette=_es(weakest.silhouette, 3)))
    return [
        (_("Estructura"), " ".join(structure)),
        (_("Clientes que no entran"),
         _("Solo los identificados con alguna venta y ventas netas positivas. El {percent} % de "
           "las ventas netas tiene cliente identificado; {without_sale} clientes sin ninguna "
           "venta y {not_positive} con ventas netas 0 o negativas quedan fuera.",
           percent=_es(block.net_sales_with_customer_pct, 1),
           without_sale=number(block.excluded_without_sale),
           not_positive=number(block.excluded_without_positive_value))),
        (_("Periodo"), _("Los grupos describen este periodo. Con otro periodo, la recencia, los "
                         "pedidos y el valor cambian, y los grupos también.")),
        (_("Moneda"), _("Cada moneda se segmenta por separado.")),
        (_("Lo que no dicen"), _("Los grupos agrupan por recencia, pedidos y valor; no explican por "
                                 "qué compra cada cliente ni predicen qué hará.")),
    ]


def _structure(silhouette: float) -> str:
    """Lectura habitual de la silueta media (Kaufman y Rousseeuw)."""
    if silhouette < 0.25:
        return (_("Por debajo de 0,25 no hay estructura apreciable: los grupos son una forma de "
                "partir a los clientes, no grupos que existan en los datos."))
    if silhouette < 0.5:
        return (_("Entre 0,25 y 0,50 la estructura es débil: los clientes forman un continuo, y "
                "los grupos lo parten de forma razonable, pero no son grupos naturales bien "
                "separados."))
    if silhouette < 0.7:
        return _("Entre 0,50 y 0,70 la estructura es razonable: los grupos están separados.")
    return _("Desde 0,70 la estructura es fuerte: los grupos están bien separados.")


def _es(value, places: int) -> str:
    return number(Decimal(f"{float(value):.{places}f}"), places)
