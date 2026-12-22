"""La ficha de un cliente (IMPROVEMENTS.md, mejora 2; D73)."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db

ALL = {"date_from": "2026-01-01", "date_to": "2026-03-31", "currency": "EUR"}
ANA = "ana/1 & cía"        # Un identificador que no cabría en la ruta.


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    sale, back, discount = LineType.SALE, LineType.RETURN, LineType.DISCOUNT
    rows = [  # mes, día, cliente, documento, tipo, importe, cantidad, producto, moneda, país
        (1, 10, ANA, "F1", sale, "100.00", 2, "A", "EUR", "ES"),
        (1, 10, ANA, "F1", sale, "50.00", 1, "B", "EUR", "ES"),
        (1, 10, ANA, "F1", discount, "-10.00", 1, None, "EUR", "ES"),
        (3, 5, ANA, "F2", sale, "30.00", 1, "A", "EUR", "FR"),
        (3, 9, ANA, "D1", back, "-50.00", -1, "B", "EUR", "ES"),
        (3, 9, ANA, "U1", sale, "7.00", 1, "A", "USD", "ES"),
        (3, 9, ANA, "F2", LineType.SHIPPING, "5.00", 1, None, "EUR", "FR"),
        (2, 1, "beto", "F3", sale, "20.00", 1, "A", "EUR", "ES"),
        (2, 2, "caro", "F4", sale, "40.00", 1, "A", "EUR", "ES")]
    for row, (month, day, customer, doc, kind, amount, units, ref, currency, country) in enumerate(rows, 2):
        make_line(batch, row=row, transaction_date=datetime(2026, month, day, 12, tzinfo=timezone.utc),
                  customer_ref=customer, document_id=doc, line_type=kind, amount=Decimal(amount),
                  quantity=Decimal(units), product_ref=ref, product_name=ref and f"Producto {ref}",
                  currency=currency, country_code=country)
    return company


def get(client, company, what, customer=ANA, **params):
    return client.get(f"/companies/{company.id}/customers/{what}",
                      params=ALL | {"customer": customer} | params)


def ok(response):
    assert response.status_code == 200, response.text
    return response.json()


def test_the_figures_of_a_customer(client, company):
    detail = ok(get(client, company, "detail"))

    assert detail["customer_ref"] == ANA
    assert detail["currencies"] == ["EUR", "USD"]
    figures = detail["indicators"]
    # 100 + 50 − 10 + 30 − 50: el envío no cuenta (D1). Pedidos: F1 y F2; la devolución no lo es.
    assert Decimal(figures["net_sales"]["value"]) == 120
    assert figures["orders"]["value"] == 2
    assert Decimal(figures["units"]["value"]) == 3
    assert Decimal(figures["average_order_value"]["value"]) == 60
    # La última compra es la última venta, no la devolución; los días, hasta el final del periodo.
    assert (detail["first_purchase"], detail["last_purchase"], detail["recency_days"]) == (
        "2026-01-10", "2026-03-05", 26)
    assert [(p["period_start"], Decimal(p["net_sales"])) for p in detail["points"]] == [
        ("2026-01-01", 140), ("2026-02-01", 0), ("2026-03-01", -20)]


def test_the_figures_are_those_of_the_customer_list(client, company):
    listed = client.get(f"/companies/{company.id}/segments/customers", params=ALL).json()["items"]
    assert len(listed) == 3

    for row in listed:
        detail = ok(get(client, company, "detail", customer=row["customer_ref"]))
        assert Decimal(detail["indicators"]["net_sales"]["value"]) == Decimal(row["monetary"])
        assert detail["indicators"]["orders"]["value"] == row["frequency"]
        assert detail["last_purchase"] == row["last_purchase"]
        assert detail["recency_days"] == row["recency_days"]
        segment = ok(get(client, company, "segment", customer=row["customer_ref"]))
        assert segment["customer"] == row


def test_a_period_and_a_place_limit_everything(client, company):
    march = ok(get(client, company, "detail", date_from="2026-03-01"))
    france = ok(get(client, company, "detail", country="FR"))

    assert Decimal(march["indicators"]["net_sales"]["value"]) == -20
    assert Decimal(france["indicators"]["net_sales"]["value"]) == 30
    assert [d["document_id"] for d in ok(get(client, company, "documents", country="FR"))["items"]] == ["F2"]
    assert [p["product_ref"] for p in ok(get(client, company, "products", country="FR"))["items"]] == ["A"]


def test_a_period_without_purchases_is_empty_not_an_error(client, company):
    detail = ok(get(client, company, "detail", date_from="2026-02-01", date_to="2026-02-28"))

    assert Decimal(detail["indicators"]["net_sales"]["value"]) == 0
    assert detail["indicators"]["orders"]["value"] == 0
    assert detail["last_purchase"] is detail["recency_days"] is None


def test_the_documents_from_newest_to_oldest_and_by_pages(client, company):
    first = ok(get(client, company, "documents", limit=2))
    second = ok(get(client, company, "documents", limit=2, cursor=first["next_cursor"]))

    items = first["items"] + second["items"]
    assert [(d["document_id"], d["day"], d["is_order"], Decimal(d["net_sales"]), Decimal(d["units"]))
            for d in items] == [("D1", "2026-03-09", False, -50, -1), ("F2", "2026-03-05", True, 30, 1),
                                ("F1", "2026-01-10", True, 140, 3)]
    assert second["next_cursor"] is None


def test_lines_without_document_go_last_in_one_row(client, db, company, make_batch, make_line):
    batch = make_batch(company, content=b"otro")
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row in (2, 3):
        make_line(batch, row=row, transaction_date=datetime(2026, 3, 20, 12, tzinfo=timezone.utc),
                  customer_ref=ANA, currency="EUR", amount=Decimal("1.00"))

    pages = [ok(get(client, company, "documents", limit=3))]
    pages.append(ok(get(client, company, "documents", limit=3, cursor=pages[0]["next_cursor"])))

    assert [d["document_id"] for d in pages[0]["items"]] == ["D1", "F2", "F1"]
    [last] = pages[1]["items"]
    assert (last["document_id"], last["day"], last["lines"], last["units"]) == (None, None, 2, None)
    # Como en el panel: con ventas sin documento, los pedidos no se pueden contar.
    assert ok(get(client, company, "detail"))["indicators"]["orders"]["available"] is False


@pytest.mark.parametrize("kind", [LineType.DISCOUNT, LineType.CANCELLATION])
def test_only_a_document_with_a_sale_is_an_order(client, company, make_batch, make_line, kind):
    batch = make_batch(company, content=b"suelto")
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    make_line(batch, transaction_date=datetime(2026, 3, 30, 12, tzinfo=timezone.utc), line_type=kind,
              customer_ref=ANA, document_id="V1", currency="EUR", amount=Decimal("-1.00"))

    newest = ok(get(client, company, "documents"))["items"][0]

    assert (newest["document_id"], newest["is_order"]) == ("V1", False)


def test_the_products_are_only_those_of_the_customer(client, company):
    first = ok(get(client, company, "products", limit=1))
    second = ok(get(client, company, "products", limit=1, cursor=first["next_cursor"]))

    assert [(p["product_ref"], p["product_name"], Decimal(p["net_sales"]), Decimal(p["units"]))
            for p in first["items"] + second["items"]] == [
        ("A", "Producto A", 130, 3), ("B", "Producto B", 0, 0)]
    # El cursor es de este cliente: no sirve para otro.
    assert get(client, company, "products", customer="beto", limit=1,
               cursor=first["next_cursor"]).status_code == 422


def test_why_a_customer_has_no_segment(client, company, make_batch, make_line):
    few = ok(get(client, company, "segment"))
    assert few["customer"]["segment"] is None
    assert "al menos 5 clientes" in few["reason"]

    out = ok(get(client, company, "segment", date_from="2026-03-06"))
    assert out["customer"] is None
    assert out["reason"]


def test_enough_customers_give_a_segment(client, company, make_batch, make_line):
    batch = make_batch(company, content=b"mas")
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for n in range(4):
        make_line(batch, row=n + 2, transaction_date=datetime(2026, 2, 3 + n, 12, tzinfo=timezone.utc),
                  customer_ref=f"c{n}", document_id=f"X{n}", currency="EUR", amount=Decimal(100 * (n + 1)))

    result = ok(get(client, company, "segment"))

    assert result["customer"]["segment"] in (1, 2, 3, 4)
    assert result["reason"] is None


@pytest.mark.parametrize("params", [{}, {"date_from": "2026-03-01"}])
def test_an_unknown_customer_does_not_exist(client, company, params):
    response = get(client, company, "detail", customer="nadie", **params)

    assert response.status_code == 404
    assert "nadie" not in response.text


def test_wrong_requests_are_explained(client, company):
    assert get(client, company, "detail", date_from="2026-04-01").status_code == 422
    assert get(client, company, "documents", cursor="no-vale").status_code == 422
    assert "Cliente" in str(get(client, company, "detail", customer="").json()["detail"])
