"""Endpoints de los segmentos (tarea 5.5, D32). El cálculo se prueba en tests/db y tests/services."""

import itertools
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.models import BatchStatus, Role

pytestmark = pytest.mark.db

PERIOD = {"date_from": "2026-03-01", "date_to": "2026-03-31", "currency": "EUR"}
_docs = itertools.count(1)


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.READER)       # Basta con poder consultar.
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)
    for kind, orders, amount, last in [("A", 1, "20.00", 3), ("B", 3, "100.00", 12),
                                       ("C", 10, "300.00", 22), ("D", 30, "1000.00", 31)]:
        for i in range(3):
            for n in range(orders):
                make_line(batch, row=next(rows), amount=Decimal(amount), currency="EUR",
                          transaction_date=datetime(2026, 3, max(1, last - i - n % 25), 12,
                                                    tzinfo=timezone.utc),
                          customer_ref=f"{kind}{i}", document_id=f"F-{next(_docs)}",
                          quantity=Decimal(1))
    return company


def test_the_segments_come_with_their_description_limitations_and_definitions(client, company):
    response = client.get(f"/companies/{company.id}/segments", params=PERIOD)

    assert response.status_code == 200
    body = response.json()
    assert (body["currency"], body["available"], body["reason"]) == ("EUR", True, None)
    assert (body["k"], body["customers"]) == (4, 12)
    assert [g["number"] for g in body["groups"]] == [1, 2, 3, 4]
    top = body["groups"][3]
    assert (top["customers"], Decimal(top["share"]), Decimal(top["net_sales"])) == (
        3, Decimal("25.0"), Decimal("90000.00"))
    assert Decimal(top["monetary"]["median"]) == Decimal("30000.00")
    assert body["overall"]["customers"] == 12
    assert [item["title"] for item in body["limitations"]][0] == "Estructura"
    assert set(body["definitions"]) >= {"variables", "silhouette", "stability", "groups"}


def test_the_customers_come_with_their_segment_and_can_be_filtered(client, company):
    url = f"/companies/{company.id}/segments/customers"

    everyone = client.get(url, params=PERIOD).json()
    top = client.get(url, params=PERIOD | {"segment": 4, "limit": 2})
    rest = client.get(url, params=PERIOD | {"segment": 4, "cursor": top.json()["next_cursor"]})

    assert len(everyone["items"]) == 12
    assert [c["customer_ref"] for c in top.json()["items"]] == ["D0", "D1"]
    assert [c["customer_ref"] for c in rest.json()["items"]] == ["D2"]
    d0 = top.json()["items"][0]
    assert (d0["segment"], d0["frequency"], Decimal(d0["monetary"]), d0["m_score"]) == (
        4, 30, Decimal("30000.00"), 4)


def test_the_customers_can_be_ordered(client, company):
    url = f"/companies/{company.id}/segments/customers"

    def first(**extra):
        return client.get(url, params=PERIOD | {"limit": 1} | extra).json()["items"][0]["customer_ref"]

    assert first() == "D0"                          # Por defecto, más ventas netas (D52).
    assert first(order="customer") == "A0"


def test_without_enough_customers_the_reason_is_given(client, company):
    response = client.get(f"/companies/{company.id}/segments",
                          params=PERIOD | {"date_from": "2026-03-31"})     # Solo el día 31.

    body = response.json()
    assert response.status_code == 200
    assert (body["available"], body["groups"], body["overall"]) == (False, [], None)
    assert "al menos 5 clientes" in body["reason"]


@pytest.mark.parametrize("path, params", [
    ("/segments", PERIOD | {"date_from": "2026-03-31", "date_to": "2026-03-01"}),
    ("/segments", {"date_from": "2026-03-01", "date_to": "2026-03-31"}),          # Sin moneda.
    ("/segments/customers", PERIOD | {"segment": 0}),
    ("/segments/customers", PERIOD | {"segment": 5}),
    ("/segments/customers", PERIOD | {"cursor": "no-es-un-cursor"}),
    ("/segments/customers", PERIOD | {"limit": 1001}),
    ("/segments/customers", PERIOD | {"order": "nombre"}),
], ids=["periodo-al-reves", "sin-moneda", "segmento-0", "segmento-5", "cursor", "limite", "orden"])
def test_wrong_requests_are_rejected(client, company, path, params):
    assert client.get(f"/companies/{company.id}{path}", params=params).status_code == 422


@pytest.mark.parametrize("order", ["customer", "net_sales", "orders", "last_purchase", "recency",
                                   "r", "f", "m", "segment"])
def test_the_customers_by_any_column_and_both_ways(client, company, order):
    url = f"/companies/{company.id}/segments/customers"
    field = {"customer": "customer_ref", "net_sales": "monetary", "orders": "frequency",
             "last_purchase": "last_purchase", "recency": "recency_days", "r": "r_score",
             "f": "f_score", "m": "m_score", "segment": "segment"}[order]

    def walk(direction):
        seen, cursor = [], None
        while True:
            body = client.get(url, params=PERIOD | {"order": order, "direction": direction, "limit": 5}
                              | ({"cursor": cursor} if cursor else {})).json()
            seen += body["items"]
            cursor = body["next_cursor"]
            if cursor is None:
                return seen

    key = (lambda v: Decimal(v)) if field == "monetary" else (lambda v: v)
    for direction, reverse in (("asc", False), ("desc", True)):
        seen = walk(direction)
        assert len(seen) == len({c["customer_ref"] for c in seen}) == 12
        # Los empates van siempre por identificador, en los dos sentidos.
        expected = sorted(sorted(seen, key=lambda c: c["customer_ref"]),
                          key=lambda c: key(c[field]), reverse=reverse)
        assert seen == expected
