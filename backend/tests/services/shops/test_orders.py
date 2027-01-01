"""Los pedidos de cada tienda, convertidos en filas y leídos como una carga (D141)."""

from datetime import date, datetime, timezone
from decimal import Decimal as D

import pytest

from app.services.imports.canonical import LineType as T
from app.services.imports.pipeline import run_import
from app.services.shops import http, shopify, woocommerce
from app.services.shops.http import Problem, ShopError, clean_address
from app.services.shops.rows import PROFILE, write

WOO = {
    "id": 727, "number": "727", "status": "refunded", "currency": "EUR", "date_created_gmt": "2026-11-02T10:00:00",
    "date_modified_gmt": "2026-11-09T10:00:00", "date_paid_gmt": "2026-11-02T10:00:00", "customer_id": 3,
    "total": "66.55", "total_tax": "11.55", "payment_method_title": "Tarjeta",
    "billing": {"first_name": "Ana", "last_name": "López", "email": "Ana@Example.com", "country": "ES", "state": "M"},
    "shipping": {"country": "", "state": ""}, "coupon_lines": [{"code": "hola10"}],
    "line_items": [
        {"id": 1, "name": "Taza - Azul", "product_id": 9, "variation_id": 12, "sku": "TZ-A", "quantity": 2,
         "subtotal": "50.00", "total": "45.00", "total_tax": "9.45"},
        {"id": 2, "name": "Plato", "product_id": 10, "variation_id": 0, "sku": "", "quantity": 1,
         "subtotal": "5.00", "total": "5.00", "total_tax": "1.05"}],
    "shipping_lines": [{"id": 3, "method_title": "Envío", "total": "5.00", "total_tax": "1.05"}],
    "fee_lines": [], "refunds": [{"id": 900}]}
REFUNDS = [
    {"id": 900, "date_created_gmt": "2026-11-09T10:00:00", "amount": "27.22", "line_items": [
        {"id": 4, "name": "Taza - Azul", "product_id": 9, "variation_id": 12, "sku": "TZ-A", "quantity": -1,
         "total": "-22.50", "total_tax": "-4.72"}]},
    {"id": 901, "date_created_gmt": "2026-11-10T10:00:00", "amount": "12.10", "line_items": []}]


def read(order, tmp_path):
    path = tmp_path / "pedidos.csv"
    write([order], path)
    result = run_import(path, PROFILE)
    assert not [i for i in result.issues if i.level == "error"], result.issues
    return result.lines


def test_a_woocommerce_order_with_its_refunds(tmp_path):
    lines = read(woocommerce.read_order(WOO, REFUNDS), tmp_path)

    assert [(x.line_type, x.product_ref, x.quantity, x.amount, x.tax_amount) for x in lines] == [
        (T.SALE, "TZ-A", D(2), D("45.00"), D("9.45")),
        (T.SALE, "ID-10", D(1), D("5.00"), D("1.05")),
        (T.SHIPPING, "ENVIO", None, D("5.00"), D("1.05")),
        (T.RETURN, "TZ-A", D(-1), D("-22.50"), D("-4.72")),
        # De los 12,10 € sin explicar, el mismo 17,36 % de impuestos que el pedido.
        (T.RETURN, None, None, D("-10.0000"), D("-2.1000"))]
    assert lines[0].discount_amount == D("5.00")
    first = lines[0]
    assert (first.customer_ref, first.customer_email, first.customer_name) == ("ana@example.com", "ana@example.com", "Ana López")
    assert (first.country_code, first.region, first.discount_reason) == ("ES", "Madrid", "hola10")
    assert first.transaction_date == datetime(2026, 11, 2, 10, tzinfo=timezone.utc)
    assert lines[3].transaction_date == datetime(2026, 11, 9, 10, tzinfo=timezone.utc)


@pytest.mark.parametrize("status, paid, expected", [
    ("cancelled", None, T.OTHER), ("on-hold", None, T.OTHER), ("enviado", "2026-11-02T10:00:00", T.SALE),
    ("presupuesto", None, T.OTHER)])
def test_only_paid_orders_are_sales(tmp_path, status, paid, expected):
    raw = WOO | {"status": status, "date_paid_gmt": paid, "refunds": []}
    assert {x.line_type for x in read(woocommerce.read_order(raw, []), tmp_path)} - {T.SHIPPING} == {expected}


def test_woocommerce_pages_never_skip_an_order(monkeypatch):
    """Tres páginas: la segunda empieza un segundo antes del último pedido de la primera."""
    everything = [WOO | {"id": n, "number": str(n), "refunds": [],
                         "date_modified_gmt": f"2026-11-02T10:{n // 60:02d}:{n % 60:02d}"} for n in range(250)]
    asked = []

    def send(address, path, **_):
        from urllib.parse import parse_qs, urlsplit
        q = {k: v[0] for k, v in parse_qs(urlsplit(path).query).items()}
        asked.append(q["modified_after"])
        found = [o for o in everything if o["date_modified_gmt"] > q["modified_after"]]
        start = (int(q["page"]) - 1) * 100
        return http.Reply(200, found[start:start + 100])

    monkeypatch.setattr(http, "send", send)
    client = woocommerce.WooCommerce("tienda.com", {"key": "ck", "secret": "cs"})
    ids = [o.id for o in client.orders(since=date(2026, 1, 1), after=None)]
    assert set(ids) == {str(n) for n in range(250)}
    assert len(asked) == 3


def money(amount):
    return {"shopMoney": {"amount": amount}}


SHOPIFY = {
    "id": "gid://shopify/Order/1", "name": "#1001", "createdAt": "2026-11-02T10:00:00Z",
    "updatedAt": "2026-11-09T10:00:00Z", "cancelledAt": None, "displayFinancialStatus": "PARTIALLY_REFUNDED",
    "currencyCode": "EUR", "taxesIncluded": True, "sourceName": "web", "test": False, "email": None,
    "discountCodes": ["BF"], "paymentGatewayNames": ["shopify_payments"],
    "customer": {"id": "gid://shopify/Customer/7", "displayName": "Ana López"}, "shippingAddress": None,
    "subtotalPriceSet": money("108.90"), "totalPriceSet": money("114.95"), "totalTaxSet": money("19.95"),
    "lineItems": {"pageInfo": {"hasNextPage": False}, "nodes": [
        {"id": "gid://shopify/LineItem/11", "sku": "TZ-A", "name": "Taza - Azul", "vendor": "Lindera", "quantity": 1,
         "originalTotalSet": money("121.00"), "discountAllocations": [], "product": {"productType": "Menaje"},
         "taxLines": [{"priceSet": money("21.00")}]}]},
    "shippingLines": {"nodes": [{"id": "gid://shopify/ShippingLine/5", "title": "Estándar",
                                 "discountedPriceSet": money("6.05"), "taxLines": [{"priceSet": money("1.05")}]}]},
    "refunds": [{"id": "gid://shopify/Refund/8", "createdAt": "2026-11-09T10:00:00Z",
                 "totalRefundedSet": money("121.00"), "refundLineItems": {"nodes": [
                     {"quantity": 1, "subtotalSet": money("121.00"), "totalTaxSet": money("21.00"),
                      "lineItem": {"id": "gid://shopify/LineItem/11", "sku": "TZ-A", "name": "Taza - Azul",
                                   "vendor": "Lindera"}}]}}]}


def test_a_shopify_order_takes_the_taxes_out_and_adds_up(tmp_path):
    lines = read(shopify.read_order(SHOPIFY, SHOPIFY["lineItems"]["nodes"]), tmp_path)

    assert [(x.line_type, x.product_ref, x.amount) for x in lines[:1]] == [(T.SALE, "TZ-A", D("100.00"))]
    # El pedido dice 108,90: faltaba por restar un descuento de 12,10 con sus impuestos.
    assert lines[1].amount + lines[1].tax_amount == D("-12.10")
    assert [(x.line_type, x.amount) for x in lines[2:]] == [(T.SHIPPING, D("5.00")), (T.RETURN, D("-100.00"))]
    assert (lines[0].customer_ref, lines[0].customer_name, lines[0].product_category) == ("ID-7", "Ana López", "Menaje")


def test_shopify_waits_when_told_and_goes_on_without_hidden_customers(monkeypatch):
    hidden = SHOPIFY | {"customer": None}
    replies = [{"access_token": "shpat_x"},
               {"errors": [{"message": "Throttled", "extensions": {"code": "THROTTLED"}}]},
               {"data": {"orders": {"pageInfo": {"hasNextPage": False}, "nodes": [hidden, hidden | {"test": True}]}},
                "errors": [{"message": "no", "path": ["orders", "nodes", 0, "customer"],
                            "extensions": {"code": "ACCESS_DENIED"}}]}]
    waited = []
    monkeypatch.setattr(shopify.time, "sleep", waited.append)
    monkeypatch.setattr(http, "send", lambda *a, **k: http.Reply(200, replies.pop(0)))
    client = shopify.Shopify("x.myshopify.com", {"key": "a", "secret": "b"})

    (order,) = client.orders(since=date(2026, 1, 1), after=None)

    assert order.shared["customer_ref"] is None
    assert waited == [2]


def test_a_shopify_app_without_permission_is_told_apart(monkeypatch):
    replies = [{"access_token": "t"}, {"data": None, "errors": [
        {"message": "no", "path": ["orders"], "extensions": {"code": "ACCESS_DENIED"}}]}]
    monkeypatch.setattr(http, "send", lambda *a, **k: http.Reply(200, replies.pop(0)))
    with pytest.raises(ShopError) as error:
        shopify.Shopify("x.myshopify.com", {"key": "a", "secret": "b"}).check()
    assert error.value.problem is Problem.CREDENTIALS


@pytest.mark.parametrize("written, clean", [
    ("https://MiTienda.com/", "mitienda.com"), ("mitienda.com/tienda/", "mitienda.com/tienda"),
    ("https://piñata.es", "xn--piata-pta.es"), (" https://a.example.com:443 ", "a.example.com")])
def test_the_address_is_cleaned(written, clean):
    assert clean_address(written) == clean


@pytest.mark.parametrize("written", [
    "http://mitienda.com", "https://127.0.0.1", "https://[::1]", "localhost", "https://mitienda.com:8080",
    "https://u:p@mitienda.com", "https://mitienda.com/?a=b", "ftp://mitienda.com", "", "https://", "https://2130706433",
    "https://mitienda.com\r\nHost: x"])
def test_other_addresses_are_refused(written):
    with pytest.raises(ValueError):
        clean = clean_address(written)
        assert "\n" not in clean and " " not in clean, clean


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.4", "192.168.1.2", "169.254.169.254", "100.64.0.1", "0.0.0.0",
                                "::1", "fd00::1", "fe80::1", "::ffff:10.0.0.1", "224.0.0.1"])
def test_a_name_of_the_internal_network_is_never_asked(monkeypatch, ip):
    """Aunque otra de sus direcciones sea pública."""
    monkeypatch.setattr(http.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("8.8.8.8", 443)), (0, 0, 0, "", (ip, 443))])
    monkeypatch.setattr(http.socket, "create_connection", lambda *a, **k: pytest.fail("no tenía que conectar"))
    with pytest.raises(ShopError) as error:
        http.send("tienda.example.com", "/x")
    assert error.value.problem is Problem.UNREACHABLE


@pytest.mark.parametrize("status, problem", [(301, "not_found"), (401, "credentials"), (404, "not_found"),
                                             (429, "busy"), (503, "unreachable"), (400, "unexpected")])
def test_each_answer_has_its_problem(status, problem):
    with pytest.raises(ShopError) as error:
        http._check(status)
    assert error.value.problem == problem
