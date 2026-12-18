"""Cálculo RFM (Etapa 5, D28).

Cada cifra esperada está calculada a mano a partir de las líneas del propio test.
"""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType
from app.services.pagination import InvalidCursor, encode_cursor
from app.services.rfm import customers, summary

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
MARCH = {"date_from": date(2026, 3, 1), "date_to": date(2026, 3, 31)}
_rows = itertools.count(2)
_docs = itertools.count(1)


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
    def add(batch, customer, when, amount, *, line_type=LineType.SALE, doc="auto",
            currency="EUR"):
        return make_line(batch, row=next(_rows), transaction_date=when, amount=Decimal(amount),
                         line_type=line_type, customer_ref=customer, currency=currency,
                         document_id=f"F-{next(_docs)}" if doc == "auto" else doc,
                         quantity=Decimal(1))
    return add


def only(result):
    """El RFM de la única moneda del periodo."""
    (block,) = result.by_currency
    return block


def by_customer(page):
    return {c.customer_ref: c for c in page.items}


# --- Las tres medidas ---------------------------------------------------------

def test_each_customer_gets_recency_frequency_and_monetary_value(db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 3, 2), "100.00", doc="F-1")
    line(b, "C-1", at(2026, 3, 2, 13), "20.00", doc="F-1")        # El mismo pedido.
    line(b, "C-1", at(2026, 3, 20), "50.00", doc="F-2")
    line(b, "C-1", at(2026, 3, 25), "-30.00", line_type=LineType.RETURN, doc="D-1")
    line(b, "C-1", at(2026, 3, 26), "-5.00", line_type=LineType.DISCOUNT, doc=None)
    line(b, "C-2", at(2026, 3, 31, 23, 30), "40.00", doc="F-3")   # El último día, en Madrid.

    page = customers(db, access=owner, currency="EUR", **MARCH)

    c1, c2 = by_customer(page)["C-1"], by_customer(page)["C-2"]
    # La última venta es la del día 20: la devolución y el descuento no son compras.
    assert (c1.last_purchase, c1.recency_days) == (date(2026, 3, 20), 11)
    assert c1.frequency == 2
    assert c1.monetary == Decimal("135.00")                        # 100 + 20 + 50 − 30 − 5.
    assert (c2.last_purchase, c2.recency_days, c2.frequency) == (date(2026, 3, 31), 0, 1)


def test_shipping_fees_and_other_lines_do_not_count(db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 3, 2), "100.00", doc="F-1")
    for other in (LineType.SHIPPING, LineType.FEE, LineType.FINANCIAL_ADJUSTMENT,
                  LineType.INVENTORY_MOVEMENT, LineType.OTHER):
        line(b, "C-1", at(2026, 3, 28), "1000.00", line_type=other, doc="F-9")

    (c1,) = customers(db, access=owner, currency="EUR", **MARCH).items

    assert (c1.monetary, c1.frequency, c1.recency_days) == (Decimal("100.00"), 1, 29)


def test_only_lines_of_the_period_in_the_company_timezone_count(db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 2, 28, 23, 30), "500.00")       # Febrero en Madrid.
    line(b, "C-1", at(2026, 3, 1, 0, 30), "10.00")          # 28/02 23:30 UTC: ya es marzo aquí.
    line(b, "C-1", at(2026, 4, 1, 0, 30), "700.00")         # Abril en Madrid.

    (c1,) = customers(db, access=owner, currency="EUR", **MARCH).items

    assert (c1.monetary, c1.frequency, c1.last_purchase) == (Decimal("10.00"), 1, date(2026, 3, 1))


def test_only_confirmed_loads_count(db, owner, company, batch, line):
    line(batch(company), "C-1", at(2026, 3, 2), "100.00")
    pending = batch(company, BatchStatus.PENDING_REVIEW)
    line(pending, "C-1", at(2026, 3, 3), "999.00")
    line(pending, "C-2", at(2026, 3, 3), "999.00")

    page = customers(db, access=owner, currency="EUR", **MARCH)

    assert [(c.customer_ref, c.monetary) for c in page.items] == [("C-1", Decimal("100.00"))]


# --- Quién entra --------------------------------------------------------------

def test_customers_without_a_sale_or_with_no_positive_value_are_counted_apart(
        db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 3, 2), "100.00")
    line(b, "SOLO-DEVUELVE", at(2026, 3, 3), "-40.00", line_type=LineType.RETURN)
    line(b, "SOLO-ANULA", at(2026, 3, 3), "-15.00", line_type=LineType.CANCELLATION)
    line(b, "DEVUELVE-TODO", at(2026, 3, 4), "60.00", doc="F-7")
    line(b, "DEVUELVE-TODO", at(2026, 3, 5), "-60.00", line_type=LineType.CANCELLATION, doc="C-7")
    line(b, "DEVUELVE-MAS", at(2026, 3, 4), "10.00")
    line(b, "DEVUELVE-MAS", at(2026, 3, 5), "-25.00", line_type=LineType.RETURN)
    line(b, None, at(2026, 3, 6), "-8.00", line_type=LineType.RETURN)     # No es un cliente.

    block = only(summary(db, access=owner, **MARCH))
    page = customers(db, access=owner, currency="EUR", **MARCH)

    assert [c.customer_ref for c in page.items] == ["C-1"]
    assert block.customers == 1
    assert block.excluded_without_sale == 2
    assert block.excluded_without_positive_value == 2


def test_lines_without_customer_are_counted_with_their_net_sales(db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 3, 2), "100.00")
    line(b, None, at(2026, 3, 3), "80.00")
    line(b, None, at(2026, 3, 4), "-20.00", line_type=LineType.RETURN)
    line(b, None, at(2026, 3, 4), "7.00", line_type=LineType.SHIPPING)      # No es venta neta.

    block = only(summary(db, access=owner, **MARCH))

    assert block.lines_without_customer == 2
    assert block.net_sales_without_customer == Decimal("60.00")
    assert block.customers == 1


def test_without_identified_customers_there_is_no_one_to_score(db, owner, company, batch, line):
    line(batch(company), None, at(2026, 3, 3), "80.00")

    block = only(summary(db, access=owner, **MARCH))

    assert block.customers == 0
    assert block.available is False                     # Cobertura del 0 % (D29).
    assert block.net_sales_with_customer_pct == Decimal("0.0")
    assert all(group.customers == 0 for group in block.recency)
    assert customers(db, access=owner, currency="EUR", **MARCH).items == []


def test_a_sale_of_a_customer_without_document_makes_the_rfm_unavailable(
        db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 3, 2), "100.00")
    line(b, "C-2", at(2026, 3, 3), "50.00", doc=None)
    line(b, None, at(2026, 3, 3), "30.00", doc=None)      # Sin cliente: no entra en el RFM.

    block = only(summary(db, access=owner, **MARCH))

    assert block.available is False
    assert "1 venta" in block.reason and "documento" in block.reason
    assert block.customers == 0
    assert customers(db, access=owner, currency="EUR", **MARCH).items == []


def test_a_sale_without_document_and_without_customer_does_not_matter(
        db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 3, 2), "100.00")
    line(b, None, at(2026, 3, 3), "30.00", doc=None)

    assert only(summary(db, access=owner, **MARCH)).available is True
    assert [c.customer_ref for c in customers(db, access=owner, currency="EUR", **MARCH).items] \
        == ["C-1"]


# --- Cobertura de los identificadores (D29) ----------------------------------------

def coverage_case(b, line, identified, unidentified, currency="EUR"):
    line(b, "C-1", at(2026, 3, 2), identified, currency=currency)
    line(b, None, at(2026, 3, 3), unidentified, currency=currency)


def test_coverage_is_the_share_of_net_sales_and_of_lines_with_customer(
        db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 3, 2), "150.00")
    line(b, "SOLO-DEVUELVE", at(2026, 3, 3), "-30.00", line_type=LineType.RETURN)  # Cuenta.
    line(b, None, at(2026, 3, 4), "20.00")
    line(b, None, at(2026, 3, 5), "7.00", line_type=LineType.SHIPPING)            # No cuenta.

    block = only(summary(db, access=owner, **MARCH))

    # Con cliente: 150 − 30 = 120 de 140, el 85,71… %. Líneas: 2 de 3.
    assert block.net_sales_with_customer_pct == Decimal("85.7")
    assert block.lines_with_customer_pct == Decimal("66.7")
    assert (block.available, block.coverage_warning) == (True, None)


@pytest.mark.parametrize("identified, unidentified, available, warned", [
    ("80.00", "20.00", True, False),            # 80 %: sin aviso.
    ("79.99", "20.01", True, True),             # Justo por debajo del 80 %: aviso.
    ("50.00", "50.00", True, True),             # 50 %: se calcula, con aviso.
    ("49.99", "50.01", False, False),           # Justo por debajo del 50 %: no disponible.
], ids=["80", "casi-80", "50", "casi-50"])
def test_coverage_thresholds(db, owner, company, batch, line, identified, unidentified,
                             available, warned):
    coverage_case(batch(company), line, identified, unidentified)

    block = only(summary(db, access=owner, **MARCH))
    page = customers(db, access=owner, currency="EUR", **MARCH)

    assert block.available is available
    assert (block.coverage_warning is not None) is warned
    assert [c.customer_ref for c in page.items] == (["C-1"] if available else [])
    assert block.customers == (1 if available else 0)


def test_low_coverage_says_why_the_rfm_is_unavailable(db, owner, company, batch, line):
    coverage_case(batch(company), line, "40.00", "60.00")

    block = only(summary(db, access=owner, **MARCH))

    assert block.net_sales_with_customer_pct == Decimal("40.0")
    assert "40,0 %" in block.reason and "50 %" in block.reason


def test_the_share_is_rounded_half_up_to_one_decimal(db, owner, company, batch, line):
    coverage_case(batch(company), line, "66.25", "33.75")

    assert only(summary(db, access=owner, **MARCH)).net_sales_with_customer_pct == Decimal("66.3")


def test_coverage_over_100_is_kept_and_explained(db, owner, company, batch, line):
    # D43: sin cliente solo hay una anulación, que resta. 110 de 100 de ventas netas.
    coverage_case(batch(company), line, "110.00", "-10.00")

    block = only(summary(db, access=owner, **MARCH))

    assert block.net_sales_with_customer_pct == Decimal("110.0")
    assert (block.available, block.coverage_warning) == (True, None)
    assert block.coverage_note == (
        "pasa del 100 % porque las líneas sin cliente restan más de lo que suman: tienen más "
        "anulaciones, devoluciones o descuentos que ventas. Por eso lo vendido a clientes "
        "identificados supera el total de ventas netas")


@pytest.mark.parametrize("unidentified", ["10.00", "0.00"], ids=["positivas", "cero"])
def test_coverage_up_to_100_has_no_note(db, owner, company, batch, line, unidentified):
    coverage_case(batch(company), line, "90.00", unidentified)

    assert only(summary(db, access=owner, **MARCH)).coverage_note is None


def test_a_coverage_warning_gives_the_share(db, owner, company, batch, line):
    coverage_case(batch(company), line, "60.00", "40.00")

    assert "60,0 %" in only(summary(db, access=owner, **MARCH)).coverage_warning


@pytest.mark.parametrize("unidentified", ["-30.00", "-10.00"], ids=["negativas", "cero"])
def test_without_positive_net_sales_the_coverage_cannot_be_measured(
        db, owner, company, batch, line, unidentified):
    coverage_case(batch(company), line, "10.00", unidentified)

    block = only(summary(db, access=owner, **MARCH))

    assert block.net_sales_with_customer_pct is None
    assert block.available is False
    assert "0 o negativas" in block.reason
    assert customers(db, access=owner, currency="EUR", **MARCH).items == []


def test_coverage_is_measured_per_currency(db, owner, company, batch, line):
    b = batch(company)
    coverage_case(b, line, "90.00", "10.00", currency="EUR")
    coverage_case(b, line, "10.00", "90.00", currency="USD")

    eur, usd = summary(db, access=owner, **MARCH).by_currency

    assert (eur.currency, eur.available, eur.net_sales_with_customer_pct) == (
        "EUR", True, Decimal("90.0"))
    assert (usd.currency, usd.available, usd.net_sales_with_customer_pct) == (
        "USD", False, Decimal("10.0"))
    assert [c.customer_ref for c in customers(db, access=owner, currency="EUR", **MARCH).items] \
        == ["C-1"]


def test_both_reasons_are_given_when_both_apply(db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 3, 2), "10.00", doc=None)
    line(b, None, at(2026, 3, 3), "90.00")

    reason = only(summary(db, access=owner, **MARCH)).reason

    assert "10,0 %" in reason and "documento" in reason


# --- Puntuaciones -------------------------------------------------------------

def test_scores_are_quintiles_with_ties_together(db, owner, company, batch, line):
    """Diez clientes con 1, 1, 1, 1, 2, 2, 3, 4, 5 y 6 pedidos.

    Puntuación = 1 + ⌊5 × p / 10⌋, con p los clientes con menos pedidos:
    1 pedido: p = 0 → 1; 2: p = 4 → 3; 3: p = 6 → 4; 4: p = 7 → 4; 5: p = 8 → 5; 6: p = 9 → 5.
    """
    b = batch(company)
    orders = [1, 1, 1, 1, 2, 2, 3, 4, 5, 6]
    for n, count in enumerate(orders):
        for _ in range(count):
            line(b, f"C-{n}", at(2026, 3, 10), "10.00")

    page = customers(db, access=owner, currency="EUR", **MARCH)

    scores = {c.customer_ref: c.f_score for c in page.items}
    assert [scores[f"C-{n}"] for n in range(10)] == [1, 1, 1, 1, 3, 3, 4, 4, 5, 5]


def test_recency_scores_more_days_worse(db, owner, company, batch, line):
    """Cinco clientes que compraron por última vez los días 1, 10, 10, 20 y 31.

    Peor es más días: p es cuántos clientes llevan más días sin comprar.
    Día 1 (30 días): p = 0 → 1; día 10: p = 1 → 2; día 20: p = 3 → 4; día 31: p = 4 → 5.
    """
    b = batch(company)
    for customer, day in [("A", 1), ("B", 10), ("C", 10), ("D", 20), ("E", 31)]:
        line(b, customer, at(2026, 3, day), "10.00")

    page = customers(db, access=owner, currency="EUR", **MARCH)

    assert [(c.customer_ref, c.recency_days, c.r_score) for c in page.items] == [
        ("A", 30, 1), ("B", 21, 2), ("C", 21, 2), ("D", 11, 4), ("E", 0, 5)]


def test_monetary_scores_more_value_better(db, owner, company, batch, line):
    b = batch(company)
    for customer, amount in [("A", "10.00"), ("B", "20.00"), ("C", "20.00"), ("D", "500.00")]:
        line(b, customer, at(2026, 3, 5), amount)

    page = customers(db, access=owner, currency="EUR", **MARCH)

    # n = 4. A: p = 0 → 1; B y C: p = 1 → 1 + ⌊5/4⌋ = 2; D: p = 3 → 1 + ⌊15/4⌋ = 4.
    assert [(c.customer_ref, c.m_score) for c in page.items] == [
        ("A", 1), ("B", 2), ("C", 2), ("D", 4)]


def test_a_single_customer_scores_one_everywhere(db, owner, company, batch, line):
    line(batch(company), "C-1", at(2026, 3, 5), "10.00")

    (c1,) = customers(db, access=owner, currency="EUR", **MARCH).items

    assert (c1.r_score, c1.f_score, c1.m_score) == (1, 1, 1)


def test_the_summary_explains_each_score_with_its_customers_and_range(
        db, owner, company, batch, line):
    b = batch(company)
    for customer, amount in [("A", "10.00"), ("B", "20.00"), ("C", "20.00"), ("D", "500.00")]:
        line(b, customer, at(2026, 3, 5), amount)

    block = only(summary(db, access=owner, **MARCH))

    assert [(g.score, g.customers, g.min, g.max) for g in block.monetary] == [
        (1, 1, Decimal("10.00"), Decimal("10.00")),
        (2, 2, Decimal("20.00"), Decimal("20.00")),
        (3, 0, None, None),
        (4, 1, Decimal("500.00"), Decimal("500.00")),
        (5, 0, None, None)]
    assert [(g.score, g.customers) for g in block.recency] == [(1, 4), (2, 0), (3, 0), (4, 0),
                                                                 (5, 0)]
    # Días y pedidos son enteros; solo el valor es un importe.
    assert (block.recency[0].min, block.frequency[0].max) == (26, 1)
    assert type(block.recency[0].min) is type(block.frequency[0].max) is int


# --- Monedas (D24) -------------------------------------------------------------

def test_each_currency_has_its_own_rfm_and_quintiles(db, owner, company, batch, line):
    b = batch(company)
    line(b, "C-1", at(2026, 3, 5), "10.00", currency="EUR")
    line(b, "C-2", at(2026, 3, 5), "90.00", currency="EUR")
    line(b, "C-1", at(2026, 3, 6), "700.00", currency="USD")    # Compra en las dos.
    line(b, None, at(2026, 3, 6), "5.00", currency="USD")

    result = summary(db, access=owner, **MARCH)
    eur = customers(db, access=owner, currency="EUR", **MARCH)
    usd = customers(db, access=owner, currency="USD", **MARCH)

    assert [(blk.currency, blk.customers, blk.lines_without_customer)
            for blk in result.by_currency] == [("EUR", 2, 0), ("USD", 1, 1)]
    assert [(c.customer_ref, c.monetary, c.m_score) for c in eur.items] == [
        ("C-1", Decimal("10.00"), 1), ("C-2", Decimal("90.00"), 3)]
    assert [(c.customer_ref, c.monetary, c.m_score) for c in usd.items] == [
        ("C-1", Decimal("700.00"), 1)]
    # El resumen también puntúa cada moneda solo con sus clientes: C-2 tiene 3, no 2.
    assert [g.customers for g in result.by_currency[0].monetary] == [1, 0, 1, 0, 0]


def test_without_sales_in_the_period_there_is_no_currency(db, owner, company, batch, line):
    line(batch(company), "C-1", at(2026, 5, 5), "10.00")

    result = summary(db, access=owner, **MARCH)

    assert (result.timezone, result.by_currency) == ("Europe/Madrid", [])


# --- Lista de clientes ----------------------------------------------------------

def test_customers_come_in_pages_ordered_by_identifier(db, owner, company, batch, line):
    b = batch(company)
    for customer in ["C-3", "C-1", "C-5", "C-2", "C-4"]:
        line(b, customer, at(2026, 3, 5), "10.00")

    first = customers(db, access=owner, currency="EUR", limit=2, **MARCH)
    second = customers(db, access=owner, currency="EUR", limit=2, after=first.next_cursor, **MARCH)
    third = customers(db, access=owner, currency="EUR", limit=2, after=second.next_cursor, **MARCH)

    assert [c.customer_ref for c in first.items + second.items + third.items] == [
        "C-1", "C-2", "C-3", "C-4", "C-5"]
    assert third.next_cursor is None


@pytest.mark.parametrize("cursor", [
    "bm8",                                                  # No es un cursor.
    encode_cursor("rfm-customers:USD", ["C-1"]),            # El de otra moneda.
    encode_cursor("rfm-customers:EUR", [1]),                # El valor no es un identificador.
    encode_cursor("rfm-customers:EUR", ["C-1", "C-2"]),
], ids=["dañado", "otra-moneda", "numero", "dos-valores"])
def test_a_cursor_of_another_listing_is_rejected(db, owner, company, batch, line, cursor):
    line(batch(company), "C-1", at(2026, 3, 5), "10.00")

    with pytest.raises(InvalidCursor):
        customers(db, access=owner, currency="EUR", after=cursor, **MARCH)


# --- Acceso y periodo -------------------------------------------------------------

def test_a_reader_can_see_the_rfm(db, access_to, company, batch, line):
    line(batch(company), "C-1", at(2026, 3, 5), "10.00")
    reader = access_to(company, Role.READER)

    assert only(summary(db, access=reader, **MARCH)).customers == 1


def test_other_companies_do_not_count(db, owner, company, make_company, batch, line):
    line(batch(company), "C-1", at(2026, 3, 5), "10.00")
    line(batch(make_company("Otra")), "C-1", at(2026, 3, 6), "900.00")

    (c1,) = customers(db, access=owner, currency="EUR", **MARCH).items

    assert (c1.monetary, c1.frequency) == (Decimal("10.00"), 1)


def test_a_period_that_ends_before_it_starts_is_rejected(db, owner):
    with pytest.raises(ValueError, match="anterior a su inicio"):
        summary(db, access=owner, date_from=date(2026, 3, 31), date_to=date(2026, 3, 1))
