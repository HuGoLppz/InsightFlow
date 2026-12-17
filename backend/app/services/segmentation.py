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
   mismos números. Cada cliente lleva el número de su grupo.

Todo es reproducible: las semillas son fijas.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_samples
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from app.services import rfm
from app.services.access import CompanyAccess
from app.services.rfm import CustomerRfm

GROUP_COUNTS = range(2, 9)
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
                   date_from: date, date_to: date, page_size: int = 1000) -> list[CustomerRfm]:
    """Todos los clientes del RFM de un periodo y una moneda, recorriendo sus páginas."""
    customers: list[CustomerRfm] = []
    cursor = None
    while True:
        page = rfm.customers(session, access=access, currency=currency, date_from=date_from,
                             date_to=date_to, limit=page_size, after=cursor)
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
        raise ValueError(f"hacen falta al menos 3 clientes para segmentar; hay {n}")
    return [_fit(features, k).evaluation for k in GROUP_COUNTS if k < n]


def describe(customers: Sequence[CustomerRfm], k: int = GROUPS) -> Segmentation:
    """Los k grupos de los clientes, descritos y evaluados (tarea 5.4, D31).

    Cada grupo se describe con lo observado y se compara con todos los clientes;
    `assignments` dice en qué grupo está cada cliente, para poder consultar las
    medidas que lo explican.
    """
    n = len(customers)
    if not 2 <= k < n:
        raise ValueError(f"con {n} clientes, el número de grupos tiene que estar entre 2 y "
                         f"{n - 1}; se pidieron {k}")
    fit = _fit(prepare(customers), k)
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


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    return (part * 100 / whole).quantize(Decimal("0.1"), ROUND_HALF_UP)
