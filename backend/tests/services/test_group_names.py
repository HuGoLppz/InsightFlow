"""Cómo se llama cada grupo de clientes (D128): lo que se ve en sus medianas, sin números."""

from decimal import Decimal

import pytest

from app.services.segmentation import Group, Segmentation, Spread, group_names


def group(number, recency, orders, net):
    def spread(value):
        return Spread(Decimal(value), Decimal(value), Decimal(value))
    return Group(number, 10, Decimal("25.0"), spread(recency), spread(orders), spread(net),
                 Decimal(100), Decimal("25.0"), None)


def names(overall, *groups):
    result = Segmentation(4, 40, 0.5, 1.0, group(0, *overall),
                          [group(n, *g) for n, g in enumerate(groups, 1)], {})
    return list(group_names(result, "EUR").values())


def test_each_group_says_in_what_it_differs_from_the_rest():
    assert names(("41", "3", "226"), ("128", "1", "78"), ("10", "3", "224"), ("45", "4", "312"),
                 ("12", "12", "982")) == [
        "Compran una vez, gastan menos y llevan más tiempo sin venir",
        "Han comprado hace poco",
        "Compran como la mayoría",
        "Compran a menudo, gastan más y han comprado hace poco"]


@pytest.mark.parametrize("own, name", [
    (("20", "6", "150"), "Compran a menudo y gastan más"),      # Justo vez y media.
    (("20", "5.9", "149"), "Compran como la mayoría"),
    (("20", "2.6", "66"), "Compran menos veces y gastan menos"),        # Menos de dos tercios.
    (("20", "2.7", "67"), "Compran como la mayoría"),
    (("20", "1", "100"), "Compran una vez"),
    (("30", "4", "100"), "Llevan más tiempo sin venir"),
    (("13", "4", "100"), "Han comprado hace poco"),
])
def test_the_steps(own, name):
    assert names(("20", "4", "100"), own) == [name]


def test_a_few_days_are_not_a_difference():
    # El triple de días, pero son dos días más: hace falta al menos una semana.
    assert names(("1", "4", "100"), ("3", "4", "100")) == ["Compran como la mayoría"]


def test_two_groups_never_have_the_same_name():
    assert names(("20", "4", "100"), ("20", "4", "90.4"), ("20", "4", "110.6")) == [
        "Compran como la mayoría (unos 90 EUR cada uno)",
        "Compran como la mayoría (unos 111 EUR cada uno)"]
