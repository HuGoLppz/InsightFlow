"""Ventas por país (InsightFlow.md §7.3, D36).

Cada cifra esperada está calculada a mano a partir de las líneas del propio test.
"""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus
from app.services.geography import NO_COUNTRY, country_evolution, country_key, countries
from app.services.imports.canonical import LineType
from app.services.indicators import Granularity, summary

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
_rows = itertools.count(2)


def at(y, m, d, h=12) -> datetime:
    return datetime(y, m, d, h, 0, tzinfo=MADRID)


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")     # Europe/Madrid.


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def batch(db, make_batch, company):
    def make(status=BatchStatus.CONFIRMED, target=None):
        b = make_batch(target or company)
        b.status = status
        if status is BatchStatus.CONFIRMED:
            b.confirmed_at = datetime.now(timezone.utc)
        db.flush()
        return b
    return make


@pytest.fixture
def line(make_line):
    def add(batch, amount, *, code=None, label=None, when=None, line_type=LineType.SALE,
            doc="F-1", customer=None, currency="EUR"):
        return make_line(batch, row=next(_rows), transaction_date=when or at(2026, 3, 10),
                         amount=Decimal(amount), line_type=line_type, document_id=doc,
                         customer_ref=customer, quantity=Decimal("1"), currency=currency,
                         country_code=code, country_label=label)
    return add


def march(db, owner):
    return countries(db, access=owner, date_from=date(2026, 3, 1), date_to=date(2026, 3, 31))


def by_key(result, currency="EUR"):
    (block,) = [b for b in result.by_currency if b.currency == currency]
    return {c.key: c for c in block.countries}


def test_iso_code_groups_different_labels_and_unknown_labels_stay_apart(db, owner, batch, line):
    b = batch()
    line(b, "100.00", code="IE", label="EIRE", doc="F-1")
    line(b, "50.00", code="IE", label="Ireland", doc="F-2")
    line(b, "30.00", label="Channel Islands", doc="F-3")
    line(b, "20.00", label="Unspecified", doc="F-4")
    line(b, "10.00", doc="F-5")                                   # Sin país.

    result = march(db, owner)

    (block,) = result.by_currency
    assert [(c.key, c.country_code, c.country_label, c.net_sales) for c in block.countries] == [
        ("IE", "IE", None, Decimal("150.00")),
        ("label:Channel Islands", None, "Channel Islands", Decimal("30.00")),
        ("label:Unspecified", None, "Unspecified", Decimal("20.00")),
        (NO_COUNTRY, None, None, Decimal("10.00")),
    ]
    assert block.net_sales == Decimal("210.00")
    assert [c.share_pct for c in block.countries] == [
        Decimal("71.4"), Decimal("14.3"), Decimal("9.5"), Decimal("4.8")]


def test_country_net_sales_follow_d1_and_add_up_to_the_panel(db, owner, batch, line):
    b = batch()
    line(b, "100.00", code="FR", doc="F-1")
    line(b, "-10.00", code="FR", doc="F-1", line_type=LineType.DISCOUNT)
    line(b, "-20.00", code="FR", doc="C-1", line_type=LineType.CANCELLATION)
    line(b, "15.00", code="FR", doc="F-1", line_type=LineType.SHIPPING)      # No cuenta (D1).
    line(b, "40.00", code="DE", doc="F-2")

    result = march(db, owner)

    assert by_key(result)["FR"].net_sales == Decimal("70.00")
    panel = summary(db, access=owner, date_from=date(2026, 3, 1), date_to=date(2026, 3, 31))
    assert result.by_currency[0].net_sales == panel.current.by_currency[0].net_sales.value


def test_orders_and_identified_customers_per_country(db, owner, batch, line):
    b = batch()
    line(b, "10.00", code="FR", doc="F-1", customer="C1")
    line(b, "10.00", code="FR", doc="F-1", customer="C1")          # Mismo pedido.
    line(b, "10.00", code="FR", doc="F-2", customer="C2")
    line(b, "10.00", code="FR", doc="F-3")                         # Sin cliente.
    line(b, "-5.00", code="FR", doc="C-9", customer="C3", line_type=LineType.CANCELLATION)

    fr = by_key(march(db, owner))["FR"]

    assert fr.orders == 3          # Documentos con venta: la anulación no es un pedido.
    assert fr.customers == 2       # Clientes con alguna venta: C3 solo anuló.


def test_orders_are_not_given_if_a_sale_of_that_country_has_no_document(db, owner, batch, line):
    b = batch()
    line(b, "10.00", code="FR", doc=None)
    line(b, "10.00", code="DE", doc="F-1")

    result = by_key(march(db, owner))

    assert result["FR"].orders is None
    assert result["DE"].orders == 1


def test_only_confirmed_loads_of_the_period_count_and_currencies_stay_apart(
        db, owner, batch, line, make_company):
    confirmed, pending = batch(), batch(BatchStatus.PENDING_REVIEW)
    line(confirmed, "10.00", code="FR")
    line(confirmed, "99.00", code="FR", when=at(2026, 4, 1, 0))     # 1 de abril en Madrid.
    line(confirmed, "7.00", code="FR", currency="GBP")
    line(pending, "50.00", code="FR")
    line(batch(target=make_company("Otra")), "80.00", code="FR")

    result = march(db, owner)

    assert [b.currency for b in result.by_currency] == ["EUR", "GBP"]
    assert by_key(result, "EUR")["FR"].net_sales == Decimal("10.00")
    assert by_key(result, "GBP")["FR"].net_sales == Decimal("7.00")


def test_share_is_not_given_when_the_currency_total_is_not_positive(db, owner, batch, line):
    b = batch()
    line(b, "10.00", code="FR")
    line(b, "-30.00", code="DE", line_type=LineType.RETURN)

    (block,) = march(db, owner).by_currency

    assert block.net_sales == Decimal("-20.00")
    assert [c.share_pct for c in block.countries] == [None, None]


def test_evolution_of_one_country_fills_empty_periods_with_zero(db, owner, batch, line):
    b = batch()
    line(b, "10.00", code="FR", when=at(2026, 1, 15))
    line(b, "5.00", code="FR", when=at(2026, 3, 2))
    line(b, "8.00", label="Channel Islands", when=at(2026, 3, 3))
    line(b, "4.00", when=at(2026, 3, 4))
    line(b, "99.00", code="FR", when=at(2026, 3, 5), currency="GBP")

    def months(key):
        return country_evolution(db, access=owner, currency="EUR", country=key,
                                 date_from=date(2026, 1, 1), date_to=date(2026, 3, 31),
                                 granularity=Granularity.MONTH)

    assert months("FR") == [(date(2026, 1, 1), Decimal("10.00")),
                            (date(2026, 2, 1), Decimal("0")),
                            (date(2026, 3, 1), Decimal("5.00"))]
    assert months("label:Channel Islands")[-1] == (date(2026, 3, 1), Decimal("8.00"))
    assert months(NO_COUNTRY)[-1] == (date(2026, 3, 1), Decimal("4.00"))


def test_country_keys_round_trip_and_bad_keys_are_rejected(db, owner):
    assert country_key("IE", "EIRE") == "IE"
    assert country_key(None, "Unspecified") == "label:Unspecified"
    assert country_key(None, None) == NO_COUNTRY
    with pytest.raises(ValueError, match="país"):
        country_evolution(db, access=owner, currency="EUR", country="label:",
                          date_from=date(2026, 1, 1), date_to=date(2026, 1, 31),
                          granularity=Granularity.MONTH)


def test_countries_are_ordered_by_net_sales_not_by_code(db, owner, batch, line):
    b = batch()
    line(b, "5.00", code="AT", doc="F-1")
    line(b, "50.00", code="ZW", doc="F-2")
    line(b, "30.00", label="Zzz", doc="F-3")
    line(b, "40.00", code="BE", doc="F-4")

    (block,) = march(db, owner).by_currency

    assert [c.key for c in block.countries] == ["ZW", "BE", "label:Zzz", "AT"]
