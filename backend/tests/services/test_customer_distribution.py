"""Distribución del valor y la actividad de los clientes (D50 y D51).

Cada cifra esperada está calculada a mano.
"""

from datetime import date
from decimal import Decimal

from app.services.customer_distribution import distribute
from app.services.rfm import CustomerRfm


def customer(ref, monetary, *, orders=1, days=0) -> CustomerRfm:
    return CustomerRfm(ref, date(2026, 3, 1), days, orders, Decimal(monetary), 1, 1, 1)


def bounds(bands):
    return [(b.min, b.max) for b in bands]


def test_customers_are_split_in_ten_equal_groups_from_most_to_least_value():
    # 20 clientes de 10, 20, … 200: suman 2.100. El primer grupo son 200 y 190.
    result = distribute([customer(f"C-{i:02}", 10 * i) for i in range(1, 21)])

    assert [d.number for d in result.value] == list(range(1, 11))
    assert [d.customers for d in result.value] == [2] * 10
    first, second, last = result.value[0], result.value[1], result.value[-1]
    assert (first.min, first.max, first.net_sales) == (190, 200, 390)
    assert (first.net_sales_share_pct, first.cumulative_share_pct) == (
        Decimal("18.6"), Decimal("18.6"))                       # 390 / 2.100 = 18,57 %.
    # 180 + 170 = 350, el 16,67 %; acumulado 740 / 2.100 = 35,24 %, no 18,6 + 16,7 = 35,3.
    assert (second.net_sales_share_pct, second.cumulative_share_pct) == (
        Decimal("16.7"), Decimal("35.2"))
    assert (last.min, last.max, last.cumulative_share_pct) == (10, 20, Decimal("100.0"))


def test_the_first_groups_take_the_remainder():
    result = distribute([customer(f"C-{i:02}", 10) for i in range(23)])

    assert [d.customers for d in result.value] == [3, 3, 3, 2, 2, 2, 2, 2, 2, 2]


def test_with_fewer_than_ten_customers_there_are_no_tenths_but_there_is_activity():
    result = distribute([customer(f"C-{i}", 10) for i in range(9)])

    assert result.value == []
    assert "al menos 10 clientes" in result.value_reason and "hay 9" in result.value_reason
    assert result.orders[0].customers == 9
    assert distribute([customer(f"C-{i}", 10) for i in range(10)]).value_reason is None


def test_customers_are_counted_by_number_of_orders():
    orders = [1, 1, 2, 3, 4, 5, 6, 10, 11, 20, 21, 500]
    result = distribute([customer(f"C-{i}", 10, orders=n) for i, n in enumerate(orders)])

    assert bounds(result.orders) == [(1, 1), (2, 2), (3, 3), (4, 5), (6, 10), (11, 20), (21, None)]
    assert [b.customers for b in result.orders] == [2, 1, 1, 2, 2, 2, 2]


def test_customers_are_counted_by_days_since_their_last_purchase():
    days = [0, 30, 31, 60, 61, 90, 91, 180, 181, 365, 366]
    result = distribute([customer(f"C-{i}", 10, days=n) for i, n in enumerate(days)])

    assert bounds(result.recency) == [
        (0, 30), (31, 60), (61, 90), (91, 180), (181, 365), (366, None)]
    assert [b.customers for b in result.recency] == [2, 2, 2, 2, 2, 1]


def test_each_band_gives_its_share_of_customers_and_of_net_sales():
    result = distribute([customer("A", "10.00"), customer("B", "20.00"),
                         customer("C", "70.00", orders=30)])

    one, many, empty = result.orders[0], result.orders[-1], result.orders[1]
    assert (one.customers, one.share_pct, one.net_sales, one.net_sales_share_pct) == (
        2, Decimal("66.7"), Decimal("30.00"), Decimal("30.0"))
    assert (many.share_pct, many.net_sales_share_pct) == (Decimal("33.3"), Decimal("70.0"))
    assert (empty.customers, empty.share_pct, empty.net_sales) == (0, Decimal("0.0"), 0)
