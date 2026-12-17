"""Clientes nuevos y recurrentes (InsightFlow.md §7.4, D37).

Cada cifra esperada está calculada a mano a partir de las líneas del propio test.
"""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus
from app.services.imports.canonical import LineType
from app.services.indicators import Granularity
from app.services.new_customers import SHORT_HISTORY_DAYS, evolution, summary

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
_rows = itertools.count(2)


def at(y, m, d, h=12, minute=0) -> datetime:
    return datetime(y, m, d, h, minute, tzinfo=MADRID)


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")     # Europe/Madrid.


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def batch(db, make_batch, company):
    def make(status=BatchStatus.CONFIRMED):
        b = make_batch(company)
        b.status = status
        if status is BatchStatus.CONFIRMED:
            b.confirmed_at = datetime.now(timezone.utc)
        db.flush()
        return b
    return make


@pytest.fixture
def line(make_line):
    def add(batch, amount, when, *, customer=None, line_type=LineType.SALE, currency="EUR"):
        return make_line(batch, row=next(_rows), transaction_date=when, amount=Decimal(amount),
                         line_type=line_type, document_id=f"F-{next(_rows)}",
                         customer_ref=customer, quantity=Decimal("1"), currency=currency)
    return add


def march(db, owner):
    return summary(db, access=owner, date_from=date(2026, 3, 1), date_to=date(2026, 3, 31))


def block(result, currency="EUR"):
    (found,) = [b for b in result.by_currency if b.currency == currency]
    return found


def test_new_is_first_sale_in_the_period_and_returning_bought_before(db, owner, batch, line):
    b = batch()
    line(b, "40.00", at(2026, 2, 10), customer="A")        # A ya había comprado: recurrente.
    line(b, "120.00", at(2026, 3, 5), customer="A")
    line(b, "50.00", at(2026, 3, 3), customer="B")         # B compra por primera vez: nuevo.
    line(b, "80.00", at(2026, 3, 4), customer="C")         # C, nuevo, con una devolución:
    line(b, "-30.00", at(2026, 3, 20), customer="C", line_type=LineType.RETURN)
    line(b, "10.00", at(2026, 1, 9), customer="D")         # D solo devuelve en marzo: no entra.
    line(b, "-10.00", at(2026, 3, 9), customer="D", line_type=LineType.RETURN)
    line(b, "99.00", at(2026, 3, 9))                       # Sin cliente: no entra.

    eur = block(march(db, owner))

    # Nuevos: B 50 + C (80 − 30) = 100, 2 de 3 clientes. Recurrentes: A 120.
    # Peso: 100 / 220 = 45,45 % → 45,5; 120 / 220 = 54,55 % → 54,5.
    assert (eur.new.customers, eur.new.share_pct, eur.new.net_sales, eur.new.net_sales_share_pct) == (
        2, Decimal("66.7"), Decimal("100.00"), Decimal("45.5"))
    assert (eur.returning.customers, eur.returning.share_pct, eur.returning.net_sales,
            eur.returning.net_sales_share_pct) == (1, Decimal("33.3"), Decimal("120.00"), Decimal("54.5"))


def test_only_confirmed_loads_count_also_for_the_history(db, owner, batch, line):
    line(batch(BatchStatus.PENDING_REVIEW), "40.00", at(2026, 2, 10), customer="B")
    line(batch(), "50.00", at(2026, 3, 3), customer="B")

    eur = block(march(db, owner))

    assert (eur.new.customers, eur.returning.customers) == (1, 0)


def test_days_are_those_of_the_company_time_zone(db, owner, batch, line):
    b = batch()
    # 28/02 23:30 en Madrid (22:30 UTC): compró antes de marzo, así que es recurrente.
    line(b, "10.00", at(2026, 2, 28, 23, 30), customer="A")
    line(b, "10.00", at(2026, 3, 10), customer="A")
    # 01/03 00:30 en Madrid es 28/02 23:30 en UTC: su primera compra es de marzo, nuevo.
    line(b, "10.00", at(2026, 3, 1, 0, 30), customer="B")

    eur = block(march(db, owner))

    assert (eur.new.customers, eur.returning.customers) == (1, 1)


def test_each_currency_has_its_own_history(db, owner, batch, line):
    b = batch()
    line(b, "10.00", at(2026, 2, 10), customer="A", currency="GBP")
    line(b, "10.00", at(2026, 3, 10), customer="A", currency="GBP")
    line(b, "10.00", at(2026, 3, 11), customer="A", currency="EUR")

    result = march(db, owner)

    assert [b.currency for b in result.by_currency] == ["EUR", "GBP"]
    assert (block(result, "EUR").new.customers, block(result, "EUR").returning.customers) == (1, 0)
    assert (block(result, "GBP").new.customers, block(result, "GBP").returning.customers) == (0, 1)


@pytest.mark.parametrize("first_day, days, short", [
    (date(2026, 1, 15), 45, True),
    (date(2025, 12, 2), 89, True),
    (date(2025, 12, 1), 90, False),           # 31 + 31 + 28 días antes del 1 de marzo.
    (date(2026, 3, 4), 0, True),              # Los datos empiezan dentro del periodo.
])
def test_says_since_when_there_is_history_and_warns_when_it_is_short(
        db, owner, batch, line, first_day, days, short):
    b = batch()
    # La historia empieza con la primera línea de la moneda, aunque no sea una venta.
    line(b, "-5.00", at(first_day.year, first_day.month, first_day.day), customer="Z",
         line_type=LineType.RETURN)
    line(b, "10.00", at(2026, 3, 10), customer="A")

    eur = block(march(db, owner))

    assert (eur.history_from, eur.history_days, eur.short_history) == (first_day, days, short)
    assert SHORT_HISTORY_DAYS == 90


def test_without_sales_there_is_no_block(db, owner, batch, line):
    line(batch(), "-10.00", at(2026, 3, 9), customer="D", line_type=LineType.RETURN)

    assert march(db, owner).by_currency == []


def test_net_sales_share_is_empty_when_the_total_is_not_positive(db, owner, batch, line):
    b = batch()
    line(b, "10.00", at(2026, 3, 3), customer="B")
    line(b, "-30.00", at(2026, 3, 4), customer="B", line_type=LineType.RETURN)

    eur = block(march(db, owner))

    assert (eur.new.net_sales, eur.new.net_sales_share_pct) == (Decimal("-20.00"), None)


def test_evolution_counts_each_customer_once_per_point(db, owner, batch, line):
    b = batch()
    line(b, "10.00", at(2026, 2, 10), customer="A")        # Febrero: A nuevo.
    line(b, "10.00", at(2026, 3, 5), customer="A")         # Marzo: A recurrente,
    line(b, "10.00", at(2026, 3, 3), customer="B")         # y B nuevo, aunque compre dos veces.
    line(b, "10.00", at(2026, 3, 20), customer="B")
    line(b, "-10.00", at(2026, 3, 21), customer="C", line_type=LineType.RETURN)   # No entra.

    points = evolution(db, access=owner, currency="EUR", date_from=date(2026, 1, 1),
                       date_to=date(2026, 3, 31), granularity=Granularity.MONTH)

    assert [(p.period_start, p.new_customers, p.returning_customers) for p in points] == [
        (date(2026, 1, 1), 0, 0), (date(2026, 2, 1), 1, 0), (date(2026, 3, 1), 1, 1)]


def test_evolution_counts_a_cut_week_from_its_calendar_start(db, owner, batch, line):
    b = batch()
    # El periodo empieza el miércoles 04/03; su semana, el lunes 02/03. B compra por
    # primera vez el martes 03/03 y vuelve el 05/03: en esa semana es nuevo.
    line(b, "10.00", at(2026, 3, 3), customer="B")
    line(b, "10.00", at(2026, 3, 5), customer="B")
    line(b, "10.00", at(2026, 3, 10), customer="B")        # La semana siguiente, recurrente.

    points = evolution(db, access=owner, currency="EUR", date_from=date(2026, 3, 4),
                       date_to=date(2026, 3, 15), granularity=Granularity.WEEK)

    assert [(p.period_start, p.new_customers, p.returning_customers) for p in points] == [
        (date(2026, 3, 2), 1, 0), (date(2026, 3, 9), 0, 1)]


def test_evolution_of_another_currency_is_apart(db, owner, batch, line):
    b = batch()
    line(b, "10.00", at(2026, 3, 3), customer="B", currency="GBP")

    points = evolution(db, access=owner, currency="EUR", date_from=date(2026, 3, 1),
                       date_to=date(2026, 3, 31), granularity=Granularity.MONTH)

    assert [(p.new_customers, p.returning_customers) for p in points] == [(0, 0)]
