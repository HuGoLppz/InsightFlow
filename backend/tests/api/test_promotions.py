"""Descuentos con motivo (D123). Los casos se calculan a mano."""

import itertools
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

PERIOD = {"date_from": "2025-01-01", "date_to": "2025-01-31"}
SALE, RETURN, DISCOUNT = LineType.SALE, LineType.RETURN, LineType.DISCOUNT


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)
    return company


@pytest.fixture
def add(company, make_batch, make_line):
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def line(doc, amount, reason=None, *, kind=SALE, off=None, month=1, **extra):
        make_line(batch, row=next(rows), line_type=kind, amount=Decimal(amount), document_id=doc,
                  discount_reason=reason, discount_amount=None if off is None else Decimal(off),
                  transaction_date=datetime(2025, month, 15, 12, tzinfo=timezone.utc),
                  **{"currency": "EUR"} | extra)
    return line


@pytest.fixture
def promotions(client, company):
    def get(**params):
        response = client.get(f"/companies/{company.id}/returns/promotions", params=PERIOD | params)
        assert response.status_code == 200, response.text
        return response.json()["by_currency"]
    return get


def row(item):
    number = lambda value: None if value is None else Decimal(value)    # noqa: E731
    return (item["name"], item["orders"], number(item["discounts"]),
            number(item["price_discounts"]), number(item["net_sales"]))


def test_a_coupon_brings_the_whole_order(add, promotions):
    add("F1", "100")
    add("F1", "-10", "VERANO10", kind=DISCOUNT)
    add("F2", "50", "verano10 ", off="5")
    add("F2", "20")
    add("F3", "999")                                    # Sin promoción: no cuenta.
    block, = promotions()

    # (100 − 10) + (50 + 20), y los 5 que ya iban restados en el precio, aparte.
    assert [row(p) for p in block["promotions"]] == [("VERANO10", 2, 10, 5, 160)]
    assert Decimal(block["promotions"][0]["average_order_value"]) == 80


def test_an_order_with_two_promotions_counts_in_both_and_once_in_the_total(add, promotions):
    add("F1", "100", "A", off="4")
    add("F1", "60", "B", off="6")
    add("F2", "40", "A", off="1")
    block, = promotions()

    assert [row(p) for p in block["promotions"]] == [("A", 2, 0, 5, 200), ("B", 1, 0, 6, 160)]
    assert (block["promoted_orders"], Decimal(block["promoted_net_sales"])) == (2, 200)


def test_discounts_without_a_reason_go_last_and_apart(add, promotions):
    add("F1", "500", off="7")
    add("F2", "10", "A")                                # Un código que no descuenta: se usó.
    add("F3", "30")
    add("F3", "-3", kind=DISCOUNT)
    block, = promotions()

    assert [row(p) for p in block["promotions"]] == [("A", 1, 0, None, 10), (None, 2, 3, 7, 527)]
    assert (block["promoted_orders"], Decimal(block["promoted_net_sales"])) == (1, 10)


def test_a_return_only_takes_away_if_it_has_the_number_of_the_order(add, promotions):
    add("F1", "100", "A")
    add("F1", "-30", kind=RETURN)
    add("DV1", "-20", "A", kind=RETURN)
    add("F1", "-50", kind=RETURN, month=2)              # Fuera del periodo.
    assert [row(p) for p in promotions()[0]["promotions"]] == [("A", 1, 0, None, 70)]


def test_without_an_order_number_only_that_line_counts(add, promotions):
    add(None, "100", "A")
    add(None, "900")
    add("F1", "10", "A")
    promotion, = promotions()[0]["promotions"]
    assert row(promotion) == ("A", None, 0, None, 110)
    assert promotion["average_order_value"] is None


def test_currencies_are_never_added_even_in_the_same_order(add, promotions):
    add("F1", "100", "A")
    add("F1", "70", "A", currency="GBP")
    assert [(b["currency"], row(b["promotions"][0])[4]) for b in promotions()] == [
        ("EUR", 100), ("GBP", 70)]


def test_with_costs_each_promotion_has_its_margin(add, promotions):
    add("F1", "100", "A", cost_amount=Decimal("60"))
    add("F1", "50", cost_amount=Decimal("20"))
    margin = promotions()[0]["promotions"][0]["margin"]
    assert (Decimal(margin["margin"]), Decimal(margin["coverage_pct"])) == (70, 100)


def test_the_filters_of_place_count(add, promotions):
    add("F1", "100", "A", store="Centro")
    add("F2", "40", "A", store="Norte")
    assert row(promotions(store="label:centro")[0]["promotions"][0]) == ("A", 1, 0, None, 100)


def test_without_discounts_there_is_nothing(add, promotions):
    add("F1", "100")
    assert promotions() == []
