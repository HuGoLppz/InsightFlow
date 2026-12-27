"""Ventas por tienda, canal y vendedor (D80).

Cada cifra esperada está calculada a mano a partir de las líneas del propio test.
"""

import itertools
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import event

from app.models import BatchStatus, ImportBatch
from app.services import indicators, origins
from app.services.imports.canonical import LineType
from app.services.imports.persistence import save_import
from app.services.imports.profile import load_profile
from app.services.places import Dimension, Place

pytestmark = pytest.mark.db

BACKEND = Path(__file__).resolve().parents[2]
MARCH = {"date_from": date(2026, 3, 1), "date_to": date(2026, 3, 31)}
READS_ALL = {"columns": {"store": "Tienda", "channel": "Canal", "seller": "Vendedor",
                         "supplier": "Proveedor", "brand": "Marca",
                         "payment_method": "Forma de pago"}}
_rows = itertools.count(2)


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")


@pytest.fixture
def owner(access_to, company):
    return access_to(company)


@pytest.fixture
def batch(db, make_batch, company):
    def make(snapshot=READS_ALL, target=None, status=BatchStatus.CONFIRMED) -> ImportBatch:
        made = make_batch(target or company)
        made.profile_snapshot, made.status = snapshot, status
        if status is BatchStatus.CONFIRMED:
            made.confirmed_at = datetime.now(timezone.utc)
        db.flush()
        return made
    return make


@pytest.fixture
def line(make_line):
    def add(batch, amount, *, day=10, kind=LineType.SALE, doc="F-1", qty="1", **values):
        return make_line(batch, row=next(_rows), amount=Decimal(amount), line_type=kind,
                         transaction_date=datetime(2026, 3, day, 12, tzinfo=timezone.utc),
                         document_id=doc, quantity=None if qty is None else Decimal(qty),
                         **{"currency": "EUR"} | values)
    return add


def stores(db, owner, dimension=Dimension.STORE, **more):
    return origins.summary(db, access=owner, dimension=dimension, **MARCH, **more)


def by_key(result) -> dict:
    (only,) = result.by_currency
    return {o.key: o for o in only.origins}


# --- La lista ---------------------------------------------------------------------

def test_each_store_with_its_figures(db, owner, batch, line):
    b = batch()
    line(b, "100.00", store="Centro", doc="F-1", qty="4", customer_ref="C1")
    line(b, "50.00", store="Centro", doc="F-2", qty="1", customer_ref="C1")
    line(b, "-30.00", store="Centro", doc="F-3", qty="-1", kind=LineType.RETURN)
    line(b, "7.00", store="Centro", doc="F-4", kind=LineType.SHIPPING)       # No es venta neta.
    line(b, "40.00", store="Norte", doc="F-5", qty="2", customer_ref="C2")
    line(b, "40.00", store="Norte", doc="F-5", qty="2", customer_ref="C3")

    (eur,) = stores(db, owner).by_currency

    assert (eur.currency, eur.net_sales) == ("EUR", Decimal("200.00"))
    assert [(o.key, o.name, o.net_sales, o.share_pct, o.orders, o.units, o.average_order_value,
             o.customers) for o in eur.origins] == [
        # 100 + 50 − 30 = 120, en 2 pedidos; 4 + 1 − 1 unidades; 120 / 200 = 60 %.
        ("label:centro", "Centro", Decimal("120.00"), Decimal("60.0"), 2, Decimal("4"),
         Decimal("60.00"), 1),
        ("label:norte", "Norte", Decimal("80.00"), Decimal("40.0"), 1, Decimal("4"),
         Decimal("80.00"), 2)]


def test_sales_without_the_value_go_apart_and_are_never_shared_out(db, owner, batch, line):
    b = batch()
    line(b, "60.00", seller="Ana")
    line(b, "40.00", doc="F-2")

    (eur,) = stores(db, owner, Dimension.SELLER).by_currency

    assert [(o.key, o.name, o.net_sales) for o in eur.origins] == [
        ("label:ana", "Ana", Decimal("60.00")), ("none", None, Decimal("40.00"))]
    assert eur.net_sales == Decimal("100.00")


def test_capitals_and_spaces_do_not_make_two_stores(db, owner, batch, line):
    b = batch()
    line(b, "10.00", channel="Tienda online")
    line(b, "10.00", channel="TIENDA  ONLINE ", doc="F-2")
    line(b, "10.00", channel="Tienda online", doc="F-3")

    (only,) = by_key(stores(db, owner, Dimension.CHANNEL)).values()

    assert (only.key, only.name, only.net_sales) == (
        "label:tienda online", "Tienda online", Decimal("30.00"))


def test_what_cannot_be_counted_has_no_figure(db, owner, batch, line):
    b = batch()
    line(b, "10.00", store="Centro", doc=None)
    line(b, "10.00", store="Norte", qty=None)
    line(b, "-10.00", store="Sur", kind=LineType.RETURN, qty="-1")

    found = by_key(stores(db, owner))

    assert (found["label:centro"].orders, found["label:centro"].average_order_value) == (None, None)
    assert (found["label:norte"].orders, found["label:norte"].units) == (1, None)
    # Solo devoluciones: ningún pedido entre el que repartir el importe.
    assert (found["label:sur"].orders, found["label:sur"].average_order_value) == (0, None)


def test_currencies_are_kept_apart(db, owner, batch, line):
    b = batch()
    line(b, "10.00", store="Centro")
    line(b, "7.00", store="Centro", currency="GBP")

    assert [(c.currency, c.net_sales) for c in stores(db, owner).by_currency] == [
        ("EUR", Decimal("10.00")), ("GBP", Decimal("7.00"))]


def test_the_list_can_be_limited_to_a_place_and_another_dimension(db, owner, batch, line):
    b = batch()
    line(b, "10.00", store="Centro", channel="Web", country_code="ES")
    line(b, "20.00", store="Norte", channel="Web", country_code="FR", doc="F-2")
    line(b, "40.00", store="Norte", channel="Mostrador", country_code="ES", doc="F-3")

    found = by_key(stores(db, owner, place=Place("ES", channel="label:web")))

    assert {key: o.net_sales for key, o in found.items()} == {"label:centro": Decimal("10.00")}


@pytest.mark.parametrize("dimension", list(Dimension))
def test_the_figures_of_each_value_are_the_ones_of_the_panel(db, owner, batch, line, dimension):
    b, name = batch(), dimension.value
    line(b, "100.00", doc="F-1", qty="3", **{name: "Uno"})
    line(b, "-5.00", doc=None, qty=None, kind=LineType.DISCOUNT, **{name: "UNO"})
    line(b, "30.00", doc="F-2", qty="2", **{name: "Dos"})
    line(b, "9.00", doc="F-3")

    listed = by_key(stores(db, owner, dimension))

    assert set(listed) == {"label:uno", "label:dos", "none"}
    for key, origin in listed.items():
        panel = indicators.summary(db, access=owner, place=Place(**{name: key}), **MARCH)
        (block,) = panel.current.by_currency
        assert (origin.net_sales, origin.orders, origin.units, origin.average_order_value) == (
            block.net_sales.value, block.orders.value, block.units.value,
            block.average_order_value.value)


def test_only_confirmed_batches_of_the_company_count(db, owner, batch, line, make_company):
    line(batch(status=BatchStatus.QUEUED), "10.00", store="Centro")
    line(batch(target=make_company("Otra")), "10.00", store="Ajena")

    assert stores(db, owner).by_currency == []
    assert origins.values(db, access=owner) == []


# --- Los valores para el filtro -----------------------------------------------------

def test_the_values_of_the_dimensions_with_data(db, owner, batch, line):
    b = batch()
    line(b, "10.00", store="Norte", seller="Ana")
    line(b, "10.00", store="Centro", seller="Ana")
    line(b, "10.00", store="CENTRO")
    line(b, "10.00", store="Centro", seller="Luis")

    # El canal se lee del archivo, pero viene siempre vacío: no hay nada que filtrar.
    assert [(d.dimension, [(v.key, v.name) for v in d.values])
            for d in origins.values(db, access=owner)] == [
        (Dimension.STORE, [("label:centro", "Centro"), ("label:norte", "Norte")]),
        (Dimension.SELLER, [("label:ana", "Ana"), ("label:luis", "Luis"), ("none", None)])]


def test_a_batch_that_does_not_read_a_dimension_has_lines_without_it(db, owner, batch, line):
    line(batch({"columns": {"store": "Tienda"}}), "10.00", store="Centro")
    line(batch({"columns": {}}), "10.00")

    ((store, values),) = [(d.dimension, d.values) for d in origins.values(db, access=owner)]

    assert store is Dimension.STORE
    assert [v.key for v in values] == ["label:centro", "none"]


def test_a_company_without_these_columns_does_not_read_its_lines(db, owner, batch, line, engine):
    line(batch({"columns": {"amount": "Importe"}}), "10.00")
    asked = []

    def note(conn, cursor, statement, *args):
        asked.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    try:
        assert origins.values(db, access=owner) == []
    finally:
        event.remove(engine, "before_cursor_execute", note)
    assert asked and not any("sales_lines" in statement for statement in asked)


# --- De un archivo a la pantalla ------------------------------------------------------

def test_from_the_example_file_to_each_store(db, owner, tmp_path):
    save_import(db, access=owner, storage=tmp_path,
                path=BACKEND / "sample-data" / "examples" / "tienda_costes_cases.csv",
                profile=load_profile(BACKEND / "tests" / "fixtures" / "tienda_costes_profile.json"))

    found = by_key(stores(db, owner))

    # Centro: 100 + 15 − 10 − 10; 10 + 1 − 1 − 1 unidades. Norte: 18 − 5 (el vale no lleva
    # unidades). Sin tienda: el regalo. Total, 108: 95 / 108 = 88,0 % y 13 / 108 = 12,0 %.
    assert {key: (o.name, o.net_sales, o.share_pct, o.orders, o.units)
            for key, o in found.items()} == {
        "label:centro": ("Centro", Decimal("95"), Decimal("88.0"), 1, Decimal("9")),
        "label:norte": ("Norte", Decimal("13"), Decimal("12.0"), 1, Decimal("3")),
        "none": (None, Decimal("0"), Decimal("0.0"), 1, Decimal("1"))}
    assert [(d.dimension.value, [v.name for v in d.values])
            for d in origins.values(db, access=owner)] == [
        ("store", ["Centro", "Norte", None]), ("channel", ["Mostrador", "Web"]),
        ("seller", ["Ana", "Luis", None])]


def test_from_the_example_file_to_each_supplier_brand_and_payment_method(db, owner, tmp_path):
    save_import(db, access=owner, storage=tmp_path,
                path=BACKEND / "sample-data" / "examples" / "tienda_impuestos_cases.csv",
                profile=load_profile(BACKEND / "tests" / "fixtures"
                                     / "tienda_impuestos_profile.json"))
    months = {"date_from": date(2026, 1, 1), "date_to": date(2026, 4, 30)}

    def net(dimension):
        found = by_key(origins.summary(db, access=owner, dimension=dimension, **months))
        return {key: o.net_sales for key, o in found.items()}

    # Loza SL: 100 − 10 = 90, escrita de dos formas. Sin proveedor: el libro (50) y el sello (5).
    assert net(Dimension.SUPPLIER) == {
        "label:loza sl": Decimal("90"), "label:infusiones sa": Decimal("20"), "none": Decimal("55")}
    assert net(Dimension.BRAND) == {"label:arena": Decimal("90"), "none": Decimal("75")}
    # F-1 se pagó con tarjeta: su perfil completa hacia abajo la segunda línea (D97), 100 + 20.
    assert net(Dimension.PAYMENT_METHOD) == {
        "label:tarjeta": Decimal("120"), "label:bizum": Decimal("50"),
        "label:efectivo": Decimal("-10"), "none": Decimal("5")}


def test_an_order_paid_in_two_ways_is_not_divided(db, owner, batch, line):
    b = batch()
    line(b, "30.00", payment_method="Tarjeta")
    line(b, "10.00", payment_method="Vale")
    line(b, "5.00")

    found = by_key(origins.summary(db, access=owner, dimension=Dimension.PAYMENT_METHOD, **MARCH))

    assert {key: (o.net_sales, o.orders) for key, o in found.items()} == {
        "label:tarjeta": (Decimal("30.00"), 1), "label:vale": (Decimal("10.00"), 1),
        "none": (Decimal("5.00"), 1)}
