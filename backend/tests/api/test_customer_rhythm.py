"""El ritmo de compra de un cliente, con lo que empieza su ficha (D132). Los casos se calculan a mano.

El último día con ventas de la empresa es el 31/12/2025, como en los clientes que se pierden.
"""

from decimal import Decimal

import pytest

from app.models import CodeKind, MergedCode
from app.services.imports.canonical import LineType
from tests.api.test_lapsing import ago, company, lapsing, refs, sell  # noqa: F401  (fixtures)

pytestmark = pytest.mark.db


@pytest.fixture
def rhythm(client, company):  # noqa: F811
    def get(customer="ana", status=200, **params):
        response = client.get(f"/companies/{company.id}/customers/rhythm",
                              params={"currency": "EUR", "customer": customer} | params)
        assert response.status_code == status, response.text
        return response.json()
    return get


def test_it_says_how_often_the_customer_buys_and_how_long_it_has_been(sell, rhythm):  # noqa: F811
    # Intervalos de 10, 20 y 40 días: mediana 20. Dos pedidos del mismo día son una compra.
    sell("ana", *ago(80, 70, 50, 10, 10))
    sell("ana", *ago(5), kind=LineType.RETURN, amount="-10.00")      # Devolver no es comprar.

    found = rhythm()

    assert found["last_day"] == "2025-12-31"
    assert (found["first_purchase"], found["last_purchase"]) == ("2025-10-12", "2025-12-21")
    assert (found["purchase_days"], Decimal(found["usual_interval_days"]), found["days_without"],
            found["state"]) == (4, 20, 10, "usual")
    assert set(found["definitions"]) == {"usual_interval", "days_without", "state"}


@pytest.mark.parametrize("days, state", [
    ([10], "first"),                        # Una compra: no hay intervalo.
    ([400], "first"),
    ([200, 10], "few"),                     # Dos: un intervalo no es una costumbre.
    ([60, 45, 30], "usual"),                # Justo el doble de 15: aún es lo normal.
    ([61, 46, 31], "late"),
    ([39, 34, 29], "usual"),                # Más del doble de 5, pero menos de 30 días.
    ([400, 390, 380], "gone"),              # Más de 12 meses.
    ([1500, 1000, 500], "usual"),           # Compra cada 500 días: ni 500 días sin venir es raro.
])
def test_whether_it_is_normal_for_that_customer(sell, rhythm, lapsing, days, state):  # noqa: F811
    sell("ana", *ago(*days))
    assert rhythm()["state"] == state
    # Es la misma regla que la lista de los que se pierden (D76).
    assert (refs(lapsing()) == ["ana"]) is (state == "late")


def test_with_one_purchase_there_is_no_usual_interval(sell, rhythm):  # noqa: F811
    sell("ana", *ago(10))
    assert (rhythm()["usual_interval_days"], rhythm()["days_without"]) == (None, 10)


def test_only_the_asked_currency_and_place_count(sell, rhythm):  # noqa: F811
    sell("ana", *ago(50, 40), store="Centro")
    sell("ana", *ago(20), store="Norte")
    sell("ana", *ago(1), currency="USD")
    assert (rhythm()["purchase_days"], rhythm(store="label:centro")["purchase_days"]) == (3, 2)
    # Quien no ha comprado ahí no tiene ritmo.
    nothing = rhythm(store="label:sur")
    assert (nothing["purchase_days"], nothing["last_purchase"], nothing["state"]) == (0, None, None)


def test_a_merged_code_is_the_same_customer(db, company, dev_user, sell, rhythm):  # noqa: F811
    sell("ana", *ago(50, 40))
    sell("ANA-2", *ago(20))
    db.add(MergedCode(company_id=company.id, kind=CodeKind.CUSTOMER, code="ANA-2", main_code="ana", joined_to="ana",
                      created_by=dev_user.id))
    db.flush()
    assert rhythm("ANA-2")["purchase_days"] == rhythm("ana")["purchase_days"] == 3


def test_a_customer_without_sales_is_not_found(sell, rhythm):  # noqa: F811
    assert "no tiene ventas" in rhythm("nadie", status=404)["detail"]
