"""Segmentación de clientes con K-Means (Etapa 5, tarea 5.3, D30).

Sin base de datos: los clientes se construyen a mano.
"""

import math
from datetime import date
from decimal import Decimal

import numpy as np
import pytest
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_samples, silhouette_score

from app.services.rfm import CustomerRfm
from app.services.segmentation import (GROUPS, SEEDS, TooAlike, describe, evaluate, prepare,
                                      segment)


def customer(ref, recency, frequency, monetary) -> CustomerRfm:
    return CustomerRfm(customer_ref=ref, last_purchase=date(2026, 3, 31), recency_days=recency,
                       frequency=frequency, monetary=Decimal(monetary), r_score=1, f_score=1,
                       m_score=1)


def blobs(per_group=30) -> list[CustomerRfm]:
    """Tres grupos muy separados, con un poco de variación dentro de cada uno."""
    rng = np.random.default_rng(7)
    groups = [(300, 1, "20"), (60, 5, "800"), (2, 40, "25000")]
    return [customer(f"{g}-{i}", max(0, round(r * rng.uniform(0.9, 1.1))),
                     max(1, round(f * rng.uniform(0.9, 1.1))),
                     str(round(float(m) * rng.uniform(0.9, 1.1), 2)))
            for g, (r, f, m) in enumerate(groups) for i in range(per_group)]


# --- Preparación de las variables ----------------------------------------------

def test_variables_are_logged_and_standardized():
    customers = [customer("A", 0, 1, "10"), customer("B", 9, 2, "100"),
                 customer("C", 99, 8, "1000")]

    features = prepare(customers)

    raw = np.array([[math.log(1 + 0), math.log(1), math.log(10)],
                    [math.log(1 + 9), math.log(2), math.log(100)],
                    [math.log(1 + 99), math.log(8), math.log(1000)]])
    expected = (raw - raw.mean(axis=0)) / raw.std(axis=0)
    assert features.shape == (3, 3)
    np.testing.assert_allclose(features, expected)
    np.testing.assert_allclose(features.mean(axis=0), 0, atol=1e-12)
    np.testing.assert_allclose(features.std(axis=0), 1)


def test_a_variable_without_variation_becomes_zero():
    features = prepare([customer("A", 5, 1, "10"), customer("B", 5, 3, "90")])

    np.testing.assert_array_equal(features[:, 0], [0, 0])
    assert not np.isnan(features).any()


# --- Evaluación del número de grupos ---------------------------------------------

def test_the_evaluation_finds_three_clear_groups():
    results = evaluate(prepare(blobs()))

    assert [r.k for r in results] == [2, 3, 4, 5, 6, 7, 8]
    best = max(results, key=lambda r: r.silhouette)
    assert best.k == 3
    assert best.silhouette > 0.8
    assert best.stability == pytest.approx(1.0)
    inertias = [r.inertia for r in results]
    assert inertias == sorted(inertias, reverse=True)       # Más grupos, menos inercia.


def test_stability_compares_the_first_seed_with_each_of_the_others():
    """Sin estructura, las semillas no coinciden: la estabilidad baja de 1."""
    features = np.random.default_rng(3).uniform(size=(200, 3))

    (five,) = [r for r in evaluate(features) if r.k == 5]

    runs = [KMeans(n_clusters=5, n_init=10, random_state=seed).fit(features).labels_
            for seed in SEEDS]
    expected = np.mean([adjusted_rand_score(runs[0], other) for other in runs[1:]])
    assert five.stability == pytest.approx(expected, abs=1e-6)
    assert five.stability < 0.95


def test_the_evaluation_is_reproducible():
    features = prepare(blobs())

    assert evaluate(features) == evaluate(features)


def test_only_group_counts_below_the_number_of_customers_are_evaluated():
    features = prepare(blobs(per_group=2))      # 6 clientes.

    assert [r.k for r in evaluate(features)] == [2, 3, 4, 5]


def test_too_few_customers_cannot_be_segmented():
    with pytest.raises(ValueError, match="al menos 3 clientes"):
        evaluate(prepare([customer("A", 1, 1, "10"), customer("B", 2, 2, "20")]))


# --- Grupos ---------------------------------------------------------------------

def test_groups_are_numbered_by_median_value_and_described():
    customers = blobs(per_group=10)

    groups = segment(customers, k=3)

    assert [g.number for g in groups] == [1, 2, 3]
    assert [g.customers for g in groups] == [10, 10, 10]
    assert [g.share for g in groups] == [Decimal("33.3")] * 3
    low, middle, high = groups
    assert low.monetary.median < middle.monetary.median < high.monetary.median
    # El grupo de menos valor es el de los clientes de hace unos 300 días y 1 pedido.
    assert 270 <= low.recency.median <= 330 and low.frequency.median == 1
    assert high.recency.min >= 0 and high.frequency.median >= 36


def test_a_group_description_gives_median_min_and_max():
    customers = [customer("A", 1, 1, "10"), customer("B", 3, 2, "30"),
                 customer("C", 400, 1, "5000"), customer("D", 500, 1, "7000")]

    groups = segment(customers, k=2)

    first, second = groups
    assert first.customers == 2 and second.customers == 2
    assert (first.recency.median, first.recency.min, first.recency.max) == (2, 1, 3)
    assert (first.monetary.median, first.monetary.min, first.monetary.max) == (
        Decimal("20.00"), Decimal("10"), Decimal("30"))
    assert (second.recency.median, second.frequency.median) == (450, 1)
    assert second.monetary.median == Decimal("6000.00")


def test_the_same_data_gives_the_same_groups():
    customers = blobs()

    assert segment(customers, k=4) == segment(customers, k=4)


def test_a_group_count_must_be_below_the_number_of_customers():
    with pytest.raises(ValueError, match="grupos"):
        segment([customer("A", 1, 1, "10"), customer("B", 2, 2, "20"),
                 customer("C", 3, 3, "30")], k=3)


# --- Descripción y evaluación de los segmentos (tarea 5.4, D31) ----------------------

def test_the_chosen_segmentation_has_four_groups_by_default():
    assert GROUPS == 4
    assert describe(blobs(per_group=10)).k == 4


def test_each_group_gives_its_net_sales_and_their_share():
    customers = [customer("A", 1, 1, "10"), customer("B", 3, 2, "30"),
                 customer("C", 400, 1, "5000"), customer("D", 500, 1, "7000")]

    first, second = describe(customers, k=2).groups

    assert (first.net_sales, first.net_sales_share) == (Decimal("40"), Decimal("0.3"))
    assert (second.net_sales, second.net_sales_share) == (Decimal("12000"), Decimal("99.7"))


def test_each_group_gives_the_mean_silhouette_of_its_customers():
    customers = blobs()

    result = describe(customers, k=3)

    labels = [result.assignments[c.customer_ref] for c in customers]
    samples = silhouette_samples(prepare(customers), labels)
    for group in result.groups:
        expected = np.mean([s for s, label in zip(samples, labels) if label == group.number])
        assert group.silhouette == pytest.approx(expected, abs=1e-6)


def test_every_customer_is_assigned_to_one_group():
    customers = blobs(per_group=10)

    result = describe(customers, k=3)

    assert set(result.assignments) == {c.customer_ref for c in customers}
    sizes = {g.number: g.customers for g in result.groups}
    assert {n: list(result.assignments.values()).count(n) for n in sizes} == sizes
    # Cada grupo claro de los datos cae entero en un solo segmento.
    for blob in ("0", "1", "2"):
        assert len({result.assignments[f"{blob}-{i}"] for i in range(10)}) == 1


def test_the_description_gives_the_figures_of_all_customers_to_compare():
    customers = [customer("A", 1, 1, "10"), customer("B", 3, 2, "30"),
                 customer("C", 400, 1, "5000"), customer("D", 500, 1, "7000")]

    result = describe(customers, k=2)

    assert (result.customers, result.overall.recency.median, result.overall.frequency.median,
            result.overall.monetary.median) == (4, Decimal("201.5"), Decimal("1.0"),
                                                Decimal("2515.00"))


def test_the_overall_figures_match_the_evaluation_of_that_group_count():
    customers = blobs()

    result = describe(customers, k=4)

    (four,) = [r for r in evaluate(prepare(customers)) if r.k == 4]
    assert (result.silhouette, result.stability) == (four.silhouette, four.stability)


def test_with_many_customers_the_group_silhouette_uses_a_fixed_sample(monkeypatch):
    monkeypatch.setattr("app.services.segmentation.SILHOUETTE_SAMPLE", 40)
    customers = blobs()       # 90 clientes.

    first, second = describe(customers, k=3), describe(customers, k=3)

    assert first == second
    assert all(-1 <= g.silhouette <= 1 for g in first.groups)
    # La misma muestra que toma scikit-learn con esa semilla.
    labels = [first.assignments[c.customer_ref] for c in customers]
    expected = silhouette_score(prepare(customers), labels, sample_size=40, random_state=SEEDS[0])
    assert first.silhouette == pytest.approx(expected, abs=1e-6)


# --- Clientes casi iguales ---------------------------------------------------------

@pytest.mark.parametrize("amounts", [["50"] * 6, ["50", "50", "50", "60", "60", "60"],
                                     ["50", "50", "60", "60", "70", "70"]])
def test_customers_that_buy_almost_the_same_cannot_be_split_into_four_groups(amounts):
    customers = [customer(f"C{i}", 3, 1, amount) for i, amount in enumerate(amounts)]

    with pytest.raises(TooAlike, match="demasiado parecidos"):
        describe(customers)


def test_four_different_customers_and_a_copy_are_enough():
    customers = [customer(f"C{i}", 3, 1, amount)
                 for i, amount in enumerate(["5", "50", "500", "5000", "5000"])]

    assert [g.customers for g in describe(customers).groups] == [1, 1, 1, 2]
