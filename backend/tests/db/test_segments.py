"""Segmentos de clientes calculados al pedirlos (tarea 5.5, D31 y D32)."""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus, Role
from app.services import segmentation
from app.services.pagination import InvalidCursor, encode_cursor
from app.services.segmentation import (CustomerOrder, customer_segment, segment_customers,
                                       segments)

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
MARCH = {"date_from": date(2026, 3, 1), "date_to": date(2026, 3, 31)}
_rows = itertools.count(2)
_docs = itertools.count(1)


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def batch(db, make_batch, company):
    b = make_batch(company)
    b.status, b.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    db.flush()
    return b


@pytest.fixture
def sale(make_line, batch):
    def add(customer, day, amount, currency="EUR"):
        make_line(batch, row=next(_rows), transaction_date=datetime(2026, 3, day, 12, tzinfo=MADRID),
                  amount=Decimal(amount), customer_ref=customer, document_id=f"F-{next(_docs)}",
                  quantity=Decimal(1), currency=currency)
    return add


@pytest.fixture
def twelve(sale):
    """Cuatro tipos de cliente muy distintos, tres de cada: de una compra pequeña a
    principios de mes a 30 pedidos grandes hasta el último día."""
    kinds = [("A", 1, "20.00", 3), ("B", 3, "100.00", 12), ("C", 10, "300.00", 22),
             ("D", 30, "1000.00", 31)]
    for kind, orders, amount, last in kinds:
        for i in range(3):
            for n in range(orders):
                sale(f"{kind}{i}", max(1, last - i - n % 25), amount)


def test_the_segments_of_a_period_are_described_and_evaluated(db, owner, twelve):
    result = segments(db, access=owner, currency="EUR", **MARCH)

    assert (result.currency, result.available, result.reason) == ("EUR", True, None)
    seg = result.segmentation
    assert seg.k == 4 and seg.customers == 12
    assert [g.number for g in seg.groups] == [1, 2, 3, 4]
    assert sum(g.customers for g in seg.groups) == 12
    assert [title for title, _ in result.limitations] == [
        "Estructura", "Clientes que no entran", "Periodo", "Moneda", "Lo que no dicen"]
    assert "100,0 %" in result.limitations[1][1]


def test_every_customer_comes_with_its_segment(db, owner, twelve):
    result = segments(db, access=owner, currency="EUR", **MARCH)

    page = segment_customers(db, access=owner, currency="EUR", limit=100, **MARCH)

    assert len(page.items) == 12 and page.next_cursor is None
    sizes = {g.number: g.customers for g in result.segmentation.groups}
    assert {n: sum(1 for c in page.items if c.segment == n) for n in sizes} == sizes
    # Cada tipo de cliente cae entero en su segmento, por orden de valor.
    by_ref = {c.customer_ref: c.segment for c in page.items}
    assert [[by_ref[f"{kind}{i}"] for i in range(3)] for kind in "ABCD"] == [
        [1, 1, 1], [2, 2, 2], [3, 3, 3], [4, 4, 4]]
    d0 = next(c for c in page.items if c.customer_ref == "D0")
    assert (d0.frequency, d0.monetary, d0.recency_days) == (30, Decimal("30000.00"), 0)


def test_the_list_can_be_filtered_by_segment_and_paged(db, owner, twelve):
    everyone = segment_customers(db, access=owner, currency="EUR", limit=100, **MARCH).items
    wanted = everyone[0].segment
    expected = [c.customer_ref for c in everyone if c.segment == wanted]

    first = segment_customers(db, access=owner, currency="EUR", segment=wanted, limit=2, **MARCH)
    refs = [c.customer_ref for c in first.items]
    cursor = first.next_cursor
    while cursor:
        page = segment_customers(db, access=owner, currency="EUR", segment=wanted, limit=2,
                                 after=cursor, **MARCH)
        refs += [c.customer_ref for c in page.items]
        cursor = page.next_cursor

    assert refs == expected
    assert all(c.segment == wanted for c in first.items)


def test_a_cursor_only_works_with_its_own_filter(db, owner, twelve):
    first = segment_customers(db, access=owner, currency="EUR", segment=1, limit=1, **MARCH)

    with pytest.raises(InvalidCursor):
        segment_customers(db, access=owner, currency="EUR", segment=2, after=first.next_cursor,
                          **MARCH)


def test_with_fewer_than_five_customers_there_are_no_segments(db, owner, sale):
    for i in range(4):
        sale(f"C{i}", 5 + i, "10.00")

    result = segments(db, access=owner, currency="EUR", **MARCH)
    page = segment_customers(db, access=owner, currency="EUR", **MARCH)

    assert (result.available, result.segmentation) == (False, None)
    assert "al menos 5 clientes" in result.reason
    assert [(c.customer_ref, c.segment) for c in page.items] == [
        ("C0", None), ("C1", None), ("C2", None), ("C3", None)]


def test_customers_that_buy_almost_the_same_have_no_segments_and_it_says_why(db, owner, sale):
    for i in range(6):
        sale(f"C{i}", 5, "50.00")

    result = segments(db, access=owner, currency="EUR", **MARCH)
    page = segment_customers(db, access=owner, currency="EUR", **MARCH)
    one, _name, reason = customer_segment(db, access=owner, currency="EUR", customer="C3", **MARCH)

    assert (result.available, result.segmentation) == (False, None)
    assert "demasiado parecidos" in result.reason and reason == result.reason
    assert [(c.customer_ref, c.segment) for c in page.items] == [(f"C{i}", None) for i in range(6)]
    assert (one.customer_ref, one.segment) == ("C3", None)


def test_segments_calculated_while_a_batch_is_confirmed_are_not_kept(
        db, owner, twelve, company, make_batch, make_line, monkeypatch):
    pending = make_batch(company, content=b"otro")
    pending.status = BatchStatus.PENDING_REVIEW
    make_line(pending, row=2, transaction_date=datetime(2026, 3, 9, 12, tzinfo=MADRID),
              amount=Decimal("700.00"), customer_ref="NUEVO", document_id="N-1",
              quantity=Decimal(1), currency="EUR")
    db.flush()
    load = segmentation.load_customers

    def load_and_confirm(*args, **kwargs):
        customers = load(*args, **kwargs)
        if pending.status is BatchStatus.PENDING_REVIEW:        # Justo después de leerlos.
            pending.status, pending.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
            db.flush()
        return customers

    monkeypatch.setattr(segmentation, "load_customers", load_and_confirm)
    segment_customers(db, access=owner, currency="EUR", **MARCH)

    assert segments(db, access=owner, currency="EUR", **MARCH).segmentation.customers == 13
    found, _name, reason = customer_segment(db, access=owner, currency="EUR", customer="NUEVO", **MARCH)
    assert found.segment in (1, 2, 3, 4) and reason is None


def test_without_rfm_there_are_no_segments_and_no_customers(db, owner, sale):
    for i in range(6):
        sale(f"C{i}", 5 + i, "10.00")
    sale(None, 20, "900.00")                              # Cobertura del 6 % (D29).

    result = segments(db, access=owner, currency="EUR", **MARCH)

    assert result.available is False
    assert "50 %" in result.reason
    assert segment_customers(db, access=owner, currency="EUR", **MARCH).items == []


def test_a_currency_without_sales_in_the_period_has_no_segments(db, owner, twelve):
    result = segments(db, access=owner, currency="USD", **MARCH)

    assert result.available is False
    assert "USD" in result.reason


def test_a_reader_can_see_the_segments(db, access_to, company, twelve):
    reader = access_to(company, Role.READER)

    assert segments(db, access=reader, currency="EUR", **MARCH).available is True


def test_segment_filters_out_of_range_are_rejected(db, owner, twelve):
    with pytest.raises(ValueError, match="segmento"):
        segment_customers(db, access=owner, currency="EUR", segment=5, **MARCH)


def test_a_page_that_ends_exactly_with_the_last_customer_has_no_next_page(db, owner, twelve):
    page = segment_customers(db, access=owner, currency="EUR", segment=4, limit=3, **MARCH)

    assert (len(page.items), page.next_cursor) == (3, None)


def test_the_limitations_give_the_coverage_of_net_sales(db, owner, twelve, sale):
    # Con cliente: 132 líneas y 3 × (20 + 3 × 100 + 10 × 300 + 30 × 1000) = 99.960.
    sale(None, 15, "11106.67")              # 1 línea más: 99,2 % de las líneas, 90,0 % del valor.

    (_, text) = segments(db, access=owner, currency="EUR", **MARCH).limitations[1]

    assert "El 90,0 % de las ventas netas" in text


# --- Orden de la lista (D52) --------------------------------------------------------

def refs_by_pages(db, owner, order, limit=2):
    refs, cursor = [], None
    while True:
        page = segment_customers(db, access=owner, currency="EUR", order=order, limit=limit,
                                 after=cursor, **MARCH)
        refs += [c.customer_ref for c in page.items]
        cursor = page.next_cursor
        if cursor is None:
            return refs


@pytest.fixture
def assorted(sale):
    """b: 300 en 1 pedido, día 5. A: 90 en 3 pedidos, día 20. C: 90 en 1 pedido, día 30.
    D: 1.000 en 2 pedidos, día 5."""
    sale("b", 5, "300.00")
    for day in (18, 19, 20):
        sale("A", day, "30.00")
    sale("C", 30, "90.00")
    sale("D", 4, "400.00")
    sale("D", 5, "600.00")


@pytest.mark.parametrize("order, expected", [
    (CustomerOrder.NET_SALES, ["D", "b", "A", "C"]),            # A y C empatan a 90.
    (CustomerOrder.ORDERS, ["A", "D", "C", "b"]),               # C y b empatan a 1 pedido.
    (CustomerOrder.LAST_PURCHASE, ["C", "A", "D", "b"]),        # D y b empatan en el día 5.
    (CustomerOrder.CUSTOMER, ["A", "C", "D", "b"]),
])
@pytest.mark.parametrize("limit", [1, 2, 3, 4])
def test_the_list_keeps_its_order_across_pages(db, owner, assorted, order, expected, limit):
    assert refs_by_pages(db, owner, order, limit) == expected


def test_the_list_opens_with_the_customers_with_most_net_sales(db, owner, assorted):
    page = segment_customers(db, access=owner, currency="EUR", limit=1, **MARCH)

    assert [c.customer_ref for c in page.items] == ["D"]


def test_a_cursor_only_works_with_its_own_order(db, owner, assorted):
    first = segment_customers(db, access=owner, currency="EUR", limit=1, **MARCH)

    with pytest.raises(InvalidCursor):
        segment_customers(db, access=owner, currency="EUR", order=CustomerOrder.ORDERS,
                          after=first.next_cursor, **MARCH)


@pytest.mark.parametrize("values", [["D"], [1, "D"], ["x", "D"], ["NaN", "D"], ["1", 2]])
def test_a_tampered_cursor_is_rejected(db, owner, assorted, values):
    cursor = encode_cursor("segment-customers:EUR:all:net_sales", values)

    with pytest.raises(InvalidCursor):
        segment_customers(db, access=owner, currency="EUR", after=cursor, **MARCH)
