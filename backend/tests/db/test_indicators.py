"""Indicadores del panel general (tarea 3.6, InsightFlow.md §7.1, D1 y D24).

Cada cifra esperada está calculada a mano a partir de las líneas del propio test.
"""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType
from app.services.indicators import Comparison, Granularity, coverage, evolution, summary

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
_rows = itertools.count(2)


def at(y, m, d, h=12, minute=0, tz=MADRID) -> datetime:
    return datetime(y, m, d, h, minute, tzinfo=tz)


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")     # Zona horaria por defecto: Europe/Madrid.


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def batch(db, make_batch):
    """Una carga en el estado indicado; confirmada por defecto."""
    def make(company, status=BatchStatus.CONFIRMED):
        b = make_batch(company)
        b.status = status
        if status is BatchStatus.CONFIRMED:
            b.confirmed_at = datetime.now(timezone.utc)
        db.flush()
        return b
    return make


@pytest.fixture
def line(make_line):
    def add(batch, when, amount, *, line_type=LineType.SALE, doc="F-1", qty="1", currency="EUR"):
        return make_line(batch, row=next(_rows), transaction_date=when, amount=Decimal(amount),
                         line_type=line_type, document_id=doc,
                         quantity=None if qty is None else Decimal(qty), currency=currency)
    return add


def march(db, owner, **kwargs):
    return summary(db, access=owner, date_from=date(2026, 3, 1), date_to=date(2026, 3, 31), **kwargs)


def only(result):
    """Los indicadores de la única moneda del periodo."""
    (block,) = result.current.by_currency
    return block


# --- Ventas netas (D1) --------------------------------------------------------

def test_net_sales_add_sales_cancellations_returns_and_discounts_only(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 2), "100.00", doc="F-1")
    line(b, at(2026, 3, 3), "-30.00", line_type=LineType.CANCELLATION, doc="F-1")
    line(b, at(2026, 3, 4), "-10.00", line_type=LineType.RETURN, doc="F-2")
    line(b, at(2026, 3, 5), "-5.00", line_type=LineType.DISCOUNT, doc="F-1", qty=None)
    for other in (LineType.SHIPPING, LineType.FEE, LineType.FINANCIAL_ADJUSTMENT,
                  LineType.INVENTORY_MOVEMENT, LineType.OTHER):
        line(b, at(2026, 3, 6), "1000.00", line_type=other, doc=None, qty=None)

    assert only(march(db, owner)).net_sales.value == Decimal("55.00")     # 100 - 30 - 10 - 5


def test_only_confirmed_batches_of_the_company_count(db, owner, company, batch, line, make_company):
    line(batch(company), at(2026, 3, 2), "100.00")
    line(batch(company, BatchStatus.PENDING_REVIEW), at(2026, 3, 2), "500.00")
    line(batch(make_company("Otra")), at(2026, 3, 2), "700.00")

    assert only(march(db, owner)).net_sales.value == Decimal("100.00")


def test_the_period_is_read_in_the_company_time_zone(db, owner, company, batch, line):
    b = batch(company)
    # 31/03 a las 23:30 en UTC ya es 1 de abril en Madrid: queda fuera de marzo.
    line(b, datetime(2026, 3, 31, 23, 30, tzinfo=timezone.utc), "100.00")
    # 28/02 a las 23:30 en UTC ya es 1 de marzo en Madrid: entra en marzo.
    line(b, datetime(2026, 2, 28, 23, 30, tzinfo=timezone.utc), "7.00")

    assert only(march(db, owner)).net_sales.value == Decimal("7.00")


# --- Pedidos, unidades e importe medio ---------------------------------------

def test_orders_are_documents_with_at_least_one_sale(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 2), "10.00", doc="F-1")
    line(b, at(2026, 3, 2), "15.00", doc="F-1")
    line(b, at(2026, 3, 3), "20.00", doc="F-2")
    line(b, at(2026, 3, 4), "-8.00", line_type=LineType.CANCELLATION, doc="C-9")   # Solo anulación.

    assert only(march(db, owner)).orders.value == 2


def test_orders_are_unavailable_when_a_sale_has_no_document(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 2), "10.00", doc="F-1")
    line(b, at(2026, 3, 3), "20.00", doc=None)

    block = only(march(db, owner))

    assert block.orders.available is False
    assert block.orders.value is None
    assert "documento" in block.orders.reason
    assert block.average_order_value.available is False


def test_units_are_net_of_cancellations_and_returns(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 2), "50.00", qty="5")
    line(b, at(2026, 3, 3), "-20.00", line_type=LineType.CANCELLATION, qty="-2")
    line(b, at(2026, 3, 4), "-10.00", line_type=LineType.RETURN, qty="-1")
    line(b, at(2026, 3, 5), "9.00", line_type=LineType.SHIPPING, qty="1", doc=None)

    assert only(march(db, owner)).units.value == Decimal("2")      # 5 - 2 - 1


def test_units_are_unavailable_when_a_sale_has_no_quantity(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 2), "50.00", qty="5")
    line(b, at(2026, 3, 3), "20.00", qty=None)

    units = only(march(db, owner)).units
    assert (units.available, units.value) == (False, None)
    assert "cantidad" in units.reason


def test_average_order_value_is_net_sales_over_orders(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 2), "100.00", doc="F-1")
    line(b, at(2026, 3, 3), "50.00", doc="F-2")
    line(b, at(2026, 3, 4), "-30.00", line_type=LineType.RETURN, doc="F-1")

    assert only(march(db, owner)).average_order_value.value == Decimal("60.00")   # 120 / 2


def test_a_period_without_sales_has_no_average(db, owner, company, batch, line):
    line(batch(company), at(2026, 3, 2), "9.00", line_type=LineType.SHIPPING, doc=None)

    block = only(march(db, owner))
    assert (block.net_sales.value, block.orders.value) == (Decimal("0"), 0)
    assert block.average_order_value.available is False


def test_an_empty_period_has_no_currencies(db, owner):
    assert march(db, owner).current.by_currency == []


# --- Monedas -----------------------------------------------------------------

def test_amounts_in_different_currencies_are_never_added(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 2), "100.00", doc="F-1", currency="EUR")
    line(b, at(2026, 3, 2), "40.00", doc="F-2", currency="GBP")
    line(b, at(2026, 3, 3), "60.00", doc="F-3", currency="GBP")

    blocks = {b.currency: b for b in march(db, owner).current.by_currency}

    assert blocks["EUR"].net_sales.value == Decimal("100.00")
    assert (blocks["GBP"].net_sales.value, blocks["GBP"].orders.value) == (Decimal("100.00"), 2)


# --- Comparación con el periodo anterior -------------------------------------

def test_the_previous_period_has_the_same_length_and_ends_the_day_before(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 1, 15), "1.00")         # Marca el inicio de los datos.
    line(b, at(2026, 1, 29), "40.00")        # 29/01 - 28/02 es el periodo anterior a marzo (31 días).
    line(b, at(2026, 1, 28), "999.00")       # Un día antes: fuera.
    line(b, at(2026, 3, 2), "100.00")

    result = march(db, owner)

    assert (result.previous.date_from, result.previous.date_to) == (date(2026, 1, 29), date(2026, 2, 28))
    (previous,) = result.previous.by_currency
    assert previous.net_sales.value == Decimal("40.00")


def test_no_comparison_when_the_data_do_not_cover_the_previous_period(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 2, 10), "40.00")        # Los datos empiezan dentro del periodo anterior.
    line(b, at(2026, 3, 2), "100.00")

    result = march(db, owner)

    assert result.previous is None
    assert result.comparison_unavailable_reason == (
        "los datos empiezan el 10/02/2026 y no cubren entero el periodo anterior "
        "(29/01/2026 – 28/02/2026)")


@pytest.mark.parametrize("compare, first_day", [
    (Comparison.PREVIOUS, date(2026, 1, 29)), (Comparison.YEAR, date(2025, 3, 1))])
@pytest.mark.parametrize("hour, minute", [(0, 30), (23, 45)])
def test_there_is_comparison_when_the_data_start_on_its_first_day(
        db, owner, company, batch, line, compare, first_day, hour, minute):
    # D75: cuenta el día, en la zona de la empresa, no la hora de la primera venta. A las
    # 00:30 de Madrid, en UTC aún es el día anterior.
    b = batch(company)
    line(b, at(first_day.year, first_day.month, first_day.day, hour, minute), "40.00")
    line(b, at(2026, 3, 2), "100.00")

    result = march(db, owner, compare=compare)

    assert result.comparison_unavailable_reason is None
    assert result.previous.date_from == first_day
    (previous,) = result.previous.by_currency
    assert previous.net_sales.value == Decimal("40.00")


@pytest.mark.parametrize("compare, second_day", [
    (Comparison.PREVIOUS, date(2026, 1, 30)), (Comparison.YEAR, date(2025, 3, 2))])
def test_no_comparison_when_the_data_start_a_day_late(db, owner, company, batch, line, compare,
                                                      second_day):
    b = batch(company)
    line(b, at(second_day.year, second_day.month, second_day.day, 0, 0), "40.00")
    line(b, at(2026, 3, 2), "100.00")

    result = march(db, owner, compare=compare)

    assert result.previous is None and result.changes is None
    assert f"empiezan el {second_day:%d/%m/%Y}" in result.comparison_unavailable_reason


# --- Comparación con el año anterior (D74) -----------------------------------

@pytest.mark.parametrize("period, year_before", [
    ((date(2026, 3, 1), date(2026, 3, 31)), (date(2025, 3, 1), date(2025, 3, 31))),
    # Año bisiesto: el 29 de febrero pasa al 28, también si es el único día.
    ((date(2024, 2, 1), date(2024, 2, 29)), (date(2023, 2, 1), date(2023, 2, 28))),
    ((date(2024, 2, 29), date(2024, 2, 29)), (date(2023, 2, 28), date(2023, 2, 28))),
    # Las mismas fechas: el año anterior bisiesto no añade su día 29.
    ((date(2025, 2, 1), date(2025, 2, 28)), (date(2024, 2, 1), date(2024, 2, 28))),
    # Un periodo que cruza el año.
    ((date(2025, 12, 15), date(2026, 1, 14)), (date(2024, 12, 15), date(2025, 1, 14))),
])
def test_the_same_dates_a_year_before(db, owner, company, batch, line, period, year_before):
    b = batch(company)
    line(b, at(2020, 1, 15), "1.00")
    (now_from, now_to), (then_from, then_to) = period, year_before
    line(b, datetime(now_to.year, now_to.month, now_to.day, 23, 30, tzinfo=MADRID), "150.00")
    for day, amount in ((then_from, "60.00"), (then_to, "40.00")):
        line(b, at(day.year, day.month, day.day), amount, doc=f"P-{amount}")
    for day in (date.fromordinal(then_from.toordinal() - 1), date.fromordinal(then_to.toordinal() + 1)):
        line(b, at(day.year, day.month, day.day), "999.00", doc=f"X-{day}")     # Fuera.

    result = summary(db, access=owner, date_from=now_from, date_to=now_to, compare=Comparison.YEAR)

    assert (result.previous.date_from, result.previous.date_to) == year_before
    (previous,), (change,) = result.previous.by_currency, result.changes
    assert previous.net_sales.value == Decimal("100.00")
    assert change.net_sales.value == Decimal("50")


def test_no_year_comparison_when_the_history_is_incomplete(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2025, 3, 2), "40.00")         # Falta el 1 de marzo de 2025.
    line(b, at(2026, 3, 2), "100.00")

    result = march(db, owner, compare=Comparison.YEAR)

    assert result.previous is None and result.changes is None
    assert result.comparison_unavailable_reason == (
        "los datos empiezan el 02/03/2025 y no cubren entero el mismo periodo del año anterior "
        "(01/03/2025 – 31/03/2025)")


def test_the_reasons_name_the_year_before(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2025, 1, 2), "1.00")
    line(b, at(2025, 3, 2), "10.00", doc="A")
    line(b, at(2025, 3, 3), "-10.00", doc="A", line_type=LineType.RETURN)
    line(b, at(2026, 3, 2), "100.00")
    line(b, at(2026, 3, 2), "5.00", currency="USD")

    eur, usd = march(db, owner, compare=Comparison.YEAR).changes

    assert eur.net_sales.reason == (
        "el mismo periodo del año anterior es 0: no se puede calcular un porcentaje")
    assert usd.net_sales.reason == "no hay datos en USD en el mismo periodo del año anterior"


# --- Evolución ---------------------------------------------------------------

def test_monthly_evolution_fills_empty_months_with_zero(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 1, 5), "10.00")
    line(b, at(2026, 1, 20), "5.00")
    line(b, at(2026, 3, 1, 0, 30), "7.00")     # 00:30 en Madrid: ya es marzo.

    (series,) = evolution(db, access=owner, date_from=date(2026, 1, 1), date_to=date(2026, 3, 31),
                          granularity=Granularity.MONTH)

    assert series.currency == "EUR"
    assert series.points == [(date(2026, 1, 1), Decimal("15.00")), (date(2026, 2, 1), Decimal("0")),
                             (date(2026, 3, 1), Decimal("7.00"))]


def test_weeks_start_on_monday(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 1), "1.00")           # Domingo: semana del lunes 23/02.
    line(b, at(2026, 3, 2), "2.00")           # Lunes.
    line(b, at(2026, 3, 8), "3.00")           # Domingo de esa misma semana.

    (series,) = evolution(db, access=owner, date_from=date(2026, 3, 1), date_to=date(2026, 3, 8),
                          granularity=Granularity.WEEK)

    assert series.points == [(date(2026, 2, 23), Decimal("1.00")), (date(2026, 3, 2), Decimal("5.00"))]


def test_daily_evolution_uses_only_net_sales_lines(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 2), "10.00")
    line(b, at(2026, 3, 2), "99.00", line_type=LineType.FEE, doc=None)
    line(b, at(2026, 3, 3), "-4.00", line_type=LineType.RETURN)

    (series,) = evolution(db, access=owner, date_from=date(2026, 3, 2), date_to=date(2026, 3, 3),
                          granularity=Granularity.DAY)

    assert series.points == [(date(2026, 3, 2), Decimal("10.00")), (date(2026, 3, 3), Decimal("-4.00"))]


# --- Acceso ------------------------------------------------------------------

def test_every_role_can_see_the_indicators(db, company, batch, line, access_to):
    line(batch(company), at(2026, 3, 2), "100.00")
    reader = access_to(company, Role.READER)
    assert only(march(db, reader)).net_sales.value == Decimal("100.00")


def test_the_period_cannot_end_before_it_starts(db, owner):
    with pytest.raises(ValueError, match="anterior"):
        summary(db, access=owner, date_from=date(2026, 3, 31), date_to=date(2026, 3, 1))


# --- Variación frente al periodo anterior (D26) --------------------------------

def changes_of(result, currency="EUR"):
    (block,) = [c for c in result.changes if c.currency == currency]
    return block


def test_the_change_is_the_difference_over_the_previous_value(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 1, 15), "1.00", doc="F-0")              # Inicio de los datos: fuera de los dos.
    line(b, at(2026, 2, 10), "40.00", doc="F-1", qty="2")    # Periodo anterior.
    line(b, at(2026, 3, 2), "100.00", doc="F-2", qty="3")    # Marzo.
    line(b, at(2026, 3, 3), "50.00", doc="F-3", qty="1")

    change = changes_of(march(db, owner))

    # Marzo: 150 de ventas, 2 pedidos, 4 unidades, 75 de media. Antes: 40, 1, 2, 40.
    assert change.net_sales.value == Decimal("275")          # (150 - 40) / 40
    assert change.orders.value == Decimal("100")
    assert change.units.value == Decimal("100")
    assert change.average_order_value.value == Decimal("87.5")
    assert change.net_sales.available and change.net_sales.reason is None


def test_the_change_is_not_rounded(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 1, 15), "1.00", doc="F-0")
    line(b, at(2026, 2, 10), "30.00", doc="F-1")
    line(b, at(2026, 3, 2), "40.00", doc="F-2")

    change = changes_of(march(db, owner))

    assert change.net_sales.value == Decimal(10) / Decimal(30) * 100   # 33,333…; se redondea al mostrar.


def test_no_change_when_the_previous_value_is_zero(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 1, 15), "1.00", doc="F-0")
    line(b, at(2026, 2, 10), "10.00", doc="F-1", qty="1")    # Venta y devolución: 0 netos.
    line(b, at(2026, 2, 11), "-10.00", doc="F-1", qty="-1", line_type=LineType.RETURN)
    line(b, at(2026, 3, 2), "100.00", doc="F-2", qty="1")

    change = changes_of(march(db, owner))

    for indicator in (change.net_sales, change.units, change.average_order_value):
        assert not indicator.available and indicator.value is None
        assert "0" in indicator.reason
    assert change.orders.value == Decimal("0")              # 1 pedido antes y 1 ahora.


def test_no_change_when_the_previous_value_is_negative(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 1, 15), "1.00", doc="F-0")
    line(b, at(2026, 2, 10), "10.00", doc="F-1")
    line(b, at(2026, 2, 11), "-30.00", doc="F-9", qty="-3", line_type=LineType.RETURN)
    line(b, at(2026, 3, 2), "100.00", doc="F-2")

    change = changes_of(march(db, owner))

    assert not change.net_sales.available
    assert "negativo" in change.net_sales.reason


def test_no_change_when_the_indicator_is_unavailable_in_a_period(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 1, 15), "1.00", doc="F-0")
    line(b, at(2026, 2, 10), "40.00", doc=None)              # Sin documento: no hay pedidos fiables.
    line(b, at(2026, 3, 2), "100.00", doc="F-2")

    change = changes_of(march(db, owner))

    assert not change.orders.available and not change.average_order_value.available
    assert "disponible" in change.orders.reason
    assert change.net_sales.value == Decimal("150")


def test_no_change_for_a_currency_without_data_in_the_previous_period(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 1, 15), "1.00", doc="F-0")
    line(b, at(2026, 2, 10), "40.00", doc="F-1")
    line(b, at(2026, 3, 2), "100.00", doc="F-2")
    line(b, at(2026, 3, 3), "70.00", doc="F-3", currency="GBP")

    result = march(db, owner)

    gbp = changes_of(result, "GBP")
    assert not gbp.net_sales.available and "GBP" in gbp.net_sales.reason
    assert changes_of(result, "EUR").net_sales.value == Decimal("150")
    assert [c.currency for c in result.changes] == [c.currency for c in result.current.by_currency]


def test_no_changes_without_comparison(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 3, 2), "100.00")                        # Los datos empiezan en marzo.

    result = march(db, owner)

    assert result.previous is None and result.changes is None


# --- Días con ventas (D27) -----------------------------------------------------

def test_without_confirmed_sales_there_are_no_days(db, owner, company, batch, line):
    line(batch(company, BatchStatus.PENDING_REVIEW), at(2026, 3, 2), "100.00")

    result = coverage(db, access=owner)

    assert (result.first_day, result.last_day) == (None, None)
    assert result.timezone == "Europe/Madrid"


def test_the_days_with_sales_are_local_days_of_the_company(db, owner, company, batch, line):
    b = batch(company)
    line(b, at(2026, 1, 15, 0, 30), "10.00")      # 14/01 a las 23:30 en UTC.
    line(b, at(2026, 3, 31, 23, 50), "20.00")     # 31/03 a las 21:50 en UTC.
    line(b, at(2026, 2, 1), "5.00")

    result = coverage(db, access=owner)

    assert (result.first_day, result.last_day) == (date(2026, 1, 15), date(2026, 3, 31))


def test_the_days_count_only_net_sales_of_confirmed_batches_of_the_company(
        db, owner, company, batch, line, make_company):
    b = batch(company)
    line(b, at(2026, 2, 1), "10.00")
    line(b, at(2026, 2, 20), "-4.00", line_type=LineType.RETURN)          # Cuenta (D1).
    line(b, at(2026, 1, 5), "7.00", line_type=LineType.SHIPPING)          # No es venta neta.
    line(b, at(2026, 4, 9), "7.00", line_type=LineType.SHIPPING)
    line(batch(company, BatchStatus.PENDING_REVIEW), at(2026, 5, 1), "99.00")
    line(batch(make_company("Otra")), at(2026, 6, 1), "99.00")

    result = coverage(db, access=owner)

    assert (result.first_day, result.last_day) == (date(2026, 2, 1), date(2026, 2, 20))
