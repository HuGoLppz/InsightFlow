"""Unir clientes o productos repetidos, deshacerlo y las sugerencias (D118)."""

import itertools
import time
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import ActivityLog, BatchStatus, MergedCode, Role
from app.services import matches
from app.services.imports.canonical import LineType
from app.services.matches import Reason, similar_names

pytestmark = pytest.mark.db


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    db.commit()
    return company


@pytest.fixture
def load(db, company, make_batch, make_line):
    """Una carga confirmada con una venta por cada elemento."""
    number = itertools.count(1)

    def new(*lines, to=None):
        batch = make_batch(to or company, content=f"carga {next(number)}".encode())
        batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
        for row, line in enumerate(lines, 2):
            values = {"currency": "EUR", "document_id": f"D{next(number)}", "amount": Decimal(10),
                      "transaction_date": datetime(2026, 3, 10, 12, tzinfo=timezone.utc)} | line
            make_line(batch, row=row, **values)
        db.commit()
        return batch
    return new


@pytest.fixture
def api(client, company):
    class Api:
        url = f"/companies/{company.id}/merges"

        def merge(self, code, main, kind="customer", status=201):
            response = client.post(self.url, json={"kind": kind, "code": code, "main_code": main})
            assert response.status_code == status, response.text
            return response.json()

        def undo(self, merge):
            assert client.delete(f"{self.url}/{merge['id']}").status_code == 204

        def suggestions(self, kind="customer"):
            response = client.get(self.url + "/suggestions", params={"kind": kind})
            assert response.status_code == 200, response.text
            return response.json()

        def pairs(self, kind="customer"):
            return [(s["reason"], s["main"]["code"], s["other"]["code"])
                    for s in self.suggestions(kind)["items"]]

        def dismiss(self, code, other, kind="customer", status=204):
            response = client.post(self.url + "/dismissals",
                                   json={"kind": kind, "code": code, "other_code": other})
            assert response.status_code == status, response.text

        def group(self, code, kind="customer"):
            found = client.get(self.url + "/group", params={"kind": kind, "code": code}).json()
            return found["main_code"], [c["code"] for c in found["codes"]]

        def spent(self):
            """Ventas netas de cada cliente en marzo."""
            response = client.get(f"/companies/{company.id}/rfm/customers", params={
                "currency": "EUR", "date_from": "2026-03-01", "date_to": "2026-03-31"})
            return {c["customer_ref"]: Decimal(c["monetary"]) for c in response.json()["items"]}
    return Api()


def customers(*codes, **values):
    return [{"customer_ref": code} | values for code in codes]


def stored(db):
    db.expire_all()
    return {(m.code, m.main_code) for m in db.scalars(select(MergedCode))}


# --- Unir y deshacer -------------------------------------------------------------

def test_there_are_no_chains(db, load, api):
    load(*customers("A", "B", "C", "D"))

    api.merge("A", "B")
    api.merge("B", "C")
    api.merge("D", "A")         # A ya cuenta como C.

    assert stored(db) == {("A", "C"), ("B", "C"), ("D", "C")}
    assert api.spent() == {"C": 40}
    assert api.group("A") == api.group("C") == ("C", ["A", "B", "D"])


def test_undoing_leaves_everything_as_it_was(db, load, api):
    load(*customers("A", "B", "C", "X"))
    api.merge("A", "B")
    api.merge("X", "A")
    before, spent = stored(db), api.spent()
    second = api.merge("B", "C")
    assert stored(db) == {("A", "C"), ("X", "C"), ("B", "C")}

    api.undo(second)

    # A y X siguen unidos a B, como antes de unir B con C.
    assert stored(db) == before == {("A", "B"), ("X", "B")}
    assert api.spent() == spent == {"B": 30, "C": 10}


def test_separating_one_in_the_middle_takes_those_joined_to_it(db, load, api):
    load(*customers("A", "B", "C", "X"))
    api.merge("X", "A")
    middle = api.merge("A", "C")
    api.merge("B", "C")

    api.undo(middle)

    assert stored(db) == {("X", "A"), ("B", "C")}


def test_a_code_is_only_in_one_group_and_there_are_no_cycles(load, api):
    load(*customers("A", "B", "C"))
    api.merge("A", "B")

    assert "ya está unido a otro" in api.merge("A", "C", status=409)["detail"]
    for code, main in (("B", "A"), ("A", "B"), ("C", "C")):
        assert "mismo cliente" in api.merge(code, main, status=409)["detail"]


def test_only_codes_with_confirmed_sales_can_be_merged(load, api, make_company):
    load(*customers("A"))
    load(*customers("DE-OTRA"), to=make_company("Otra"))

    for code in ("NO-EXISTE", "DE-OTRA"):
        detail = api.merge(code, "A", status=404)["detail"]
        assert code not in detail       # Puede ser un dato personal.


def test_customers_and_products_do_not_mix(db, load, api):
    load(*customers("A", "B", product_ref="A"), {"product_ref": "B"})

    api.merge("A", "B", kind="product")

    assert api.spent() == {"A": 10, "B": 10}
    assert api.group("A") == ("A", []) and api.group("A", "product") == ("B", ["A"])


def test_a_later_import_comes_in_merged_and_reverting_breaks_nothing(client, company, load, api):
    load(*customers("B"))
    first = load(*customers("A"))
    merge = api.merge("A", "B")

    load(*customers("A"))
    assert api.spent() == {"B": 30}

    # Sin ninguna venta de A, la unión sigue ahí para la próxima carga y se puede deshacer.
    assert client.post(f"/companies/{company.id}/imports/{first.id}/revert").status_code == 200
    assert api.spent() == {"B": 20}
    api.undo(merge)
    assert api.spent() == {"A": 10, "B": 10}


def test_the_list_says_who_and_when_the_latest_first(client, load, api, dev_user):
    load({"product_ref": "P1", "product_name": "Taza"}, {"product_ref": "P2", "product_name": "Taza roja"},
         {"product_ref": "P3"})
    api.merge("P1", "P2", "product")
    api.merge("P3", "P2", "product")

    page = client.get(api.url, params={"kind": "product", "limit": 1}).json()
    rest = client.get(api.url, params={"kind": "product", "limit": 1, "cursor": page["next_cursor"]}).json()

    assert [m["code"] for m in page["items"] + rest["items"]] == ["P3", "P1"]
    assert rest["next_cursor"] is None
    assert rest["items"][0] | {"id": 0, "created_at": 0} == {
        "id": 0, "created_at": 0, "kind": "product", "code": "P1", "name": "Taza", "main_code": "P2",
        "main_name": "Taza roja", "user_name": dev_user.display_name}
    assert client.get(api.url, params={"kind": "customer"}).json()["items"] == []


def test_the_activity_never_names_a_customer(db, load, api):
    load(*customers("ana@example.com", "ANA", product_ref="P1"), {"product_ref": "P2"})

    api.undo(api.merge("ana@example.com", "ANA"))
    api.merge("P1", "P2", "product")

    entries = {(e.action, e.target, e.detail) for e in db.scalars(select(ActivityLog))}
    assert entries == {("merge.created", "", "customer"), ("merge.undone", "", "customer"),
                       ("merge.created", "P1 → P2", "product")}


@pytest.mark.parametrize("role, allowed", [(Role.OWNER, True), (Role.ADMIN, True),
                                           (Role.ANALYST, False), (Role.READER, False)])
def test_only_owners_and_admins_merge(db, client, dev_user, make_company, join, load, role, allowed):
    company = make_company("Con otro rol")
    join(dev_user, company, role)
    load(*customers("A", "B"), to=company)
    url = f"/companies/{company.id}/merges"

    statuses = [client.get(url, params={"kind": "customer"}).status_code,
                client.get(url + "/suggestions", params={"kind": "customer"}).status_code,
                client.post(url + "/dismissals",
                            json={"kind": "customer", "code": "A", "other_code": "B"}).status_code]
    response = client.post(url, json={"kind": "customer", "code": "A", "main_code": "B"})

    assert statuses == ([200, 200, 204] if allowed else [403] * 3)
    assert response.status_code == (201 if allowed else 403)
    # Qué reúne una ficha lo ven todos.
    assert client.get(url + "/group", params={"kind": "customer", "code": "A"}).status_code == 200


def test_the_search_finds_the_main_one_by_any_of_its_codes(client, company, load, api):
    load({"product_ref": "VIEJO", "product_name": "Jarrón"}, {"product_ref": "NUEVO", "product_name": "Florero"},
         {"product_ref": "NUEVO", "product_name": "Florero"})
    api.merge("VIEJO", "NUEVO", "product")

    for q in ("viejo", "jarr", "nuevo"):
        found = client.get(f"/companies/{company.id}/search", params={"q": q}).json()["products"]
        assert [(p["product_ref"], p["product_name"]) for p in found] == [("NUEVO", "Florero")]


# --- Sugerencias -----------------------------------------------------------------

def test_similar_customers_by_code_or_email(load, api):
    load(*customers("0042", "42", "42"), *customers("ana ruiz", "Ana Ruiz", "Ana Ruiz"),
         *customers("X1", "X1", customer_email="Luz@example.com"), *customers("Y9", customer_email="luz@example.com"),
         *customers("Z", "W"))

    # Primero el código y después el correo; de principal, el que tiene más ventas.
    assert api.pairs() == [("same_code", "42", "0042"), ("same_code", "Ana Ruiz", "ana ruiz"),
                           ("same_email", "X1", "Y9")]
    assert "luz" not in str(api.suggestions()).lower()


def test_an_email_shared_by_many_customers_identifies_nobody(load, api):
    load(*customers(*"ABCDEF", customer_email="tienda@example.com"))

    assert api.pairs() == []


def test_each_suggestion_shows_the_sales_of_both(load, api):
    at = lambda day: datetime(2026, 3, day, 23, 30, tzinfo=timezone.utc)       # noqa: E731
    load({"customer_ref": "A1", "amount": Decimal("10.50"), "document_id": "F1", "transaction_date": at(1)},
         {"customer_ref": "A1", "amount": Decimal("4.50"), "document_id": "F1", "transaction_date": at(1)},
         {"customer_ref": "A1", "amount": Decimal("-5"), "document_id": "F2", "line_type": LineType.RETURN,
          "transaction_date": at(9)},
         {"customer_ref": "A1", "amount": Decimal("7"), "currency": "USD", "document_id": "F3",
          "transaction_date": at(4)},
         {"customer_ref": "a1", "amount": Decimal("3"), "document_id": "F4", "transaction_date": at(6)})

    [found] = api.suggestions()["items"]

    # Las 23:30 en UTC ya son el día siguiente en Madrid. Las monedas no se suman.
    assert found["main"] == {
        "code": "A1", "name": None, "first_sale": "2026-03-02", "last_sale": "2026-03-05",
        "sales": [{"currency": "EUR", "net_sales": "10.0000", "orders": 1},
                  {"currency": "USD", "net_sales": "7.0000", "orders": 1}]}
    assert found["other"]["sales"] == [{"currency": "EUR", "net_sales": "3.0000", "orders": 1}]


def test_what_is_dismissed_does_not_come_back(load, api):
    load(*customers("a", "A", "A", "a ", "a ", "a "))
    assert api.pairs() == [("same_code", "a ", "A"), ("same_code", "a ", "a")]

    api.dismiss("a", "a ")
    api.dismiss("a ", "a")          # Dos veces, en el otro orden: no falla.
    assert api.pairs() == [("same_code", "a ", "A"), ("same_code", "A", "a")]

    api.dismiss("a", "A")
    assert api.pairs() == [("same_code", "a ", "A")]

    # Tampoco vuelve porque uno de los dos se una a otro.
    api.merge("A", "a ")
    assert api.pairs() == []


def test_what_is_merged_is_not_suggested(load, api):
    load(*customers("a", "A", "A"))
    merge = api.merge("a", "A")
    assert api.pairs() == []

    api.undo(merge)
    assert api.pairs() == [("same_code", "A", "a")]


def test_similar_products(load, api):
    load({"product_ref": "1", "product_name": "Lámpara de pie"}, {"product_ref": "1", "product_name": "Lámpara de pie"},
         {"product_ref": "2", "product_name": "LAMPARA  DE-PIE"}, {"product_ref": "3", "product_name": "Lampra de pie"},
         {"product_ref": "4", "product_name": "Vela 10 cm"}, {"product_ref": "5", "product_name": "Vela 12 cm"})

    found = api.suggestions("product")

    assert [(s["reason"], s["main"]["code"], s["other"]["code"]) for s in found["items"]] == [
        ("same_name", "1", "2"), ("similar_name", "1", "3")]
    assert found["items"][0]["other"]["name"] == "LAMPARA  DE-PIE"
    assert (found["more"], found["complete"]) == (False, True)


def test_nothing_is_merged_by_itself(db, load, api):
    load(*customers("a", "A"))
    api.suggestions()
    api.suggestions("product")

    assert stored(db) == set()


def test_there_is_a_limit_and_it_is_said(load, api, monkeypatch):
    monkeypatch.setattr(matches, "MAX_ITEMS", 2)
    monkeypatch.setattr(matches, "MAX_PRODUCTS", 5)
    load(*[{"product_ref": f"{form}{n}", "product_name": f"Producto {'abc'[n]}{form * 3}"}
           for n in range(3) for form in "xX"])

    found = api.suggestions("product")

    assert len(found["items"]) == 2 and found["complete"] is False


def test_a_slow_search_is_cut_and_it_is_said(load, api, monkeypatch):
    load(*customers("a", "A"))
    monkeypatch.setattr(matches, "SECONDS", 0.05)
    slow = matches.search.entries
    monkeypatch.setattr(matches.search, "entries", lambda *args: slow(*args).where(
        matches.func.pg_sleep(1).is_not(None)))

    assert api.suggestions() == {"items": [], "more": False, "complete": False}
    # Y la sesión sigue sirviendo, sin ese límite.
    monkeypatch.undo()
    assert api.pairs() == [("same_code", "A", "a")]


@pytest.mark.parametrize("a, b, reason", [
    ("Taza Roja", "taza roja.", Reason.SAME_NAME),
    ("Café molido", "CAFE MOLIDO", Reason.SAME_NAME),
    ("Porta velas", "Portavelas", Reason.SAME_NAME),
    ("Taza roja", "Roja, taza", Reason.SIMILAR_NAME),
    ("Cuaderno rayado", "Cuadreno rayado", Reason.SIMILAR_NAME),       # Dos letras bailadas.
    ("Cuaderno rayado", "Cuadernos rayado", Reason.SIMILAR_NAME),
    ("Vela 10", "Vela 12", None),
    ("Aceite 1,5 l", "Aceite 15 l", None),
    ("Aceite 1,5 l", "Aceite 1.5 L", Reason.SAME_NAME),
    ("Camiseta S", "Camiseta M", None),
    ("Camiseta XL azul", "Camiseta L azul", None),
    ("Taza roja", "Plato rojo", None),
    ("¡!", "???", None),
])
def test_which_names_are_alike(a, b, reason):
    groups, complete = similar_names([("1", a), ("2", b)], time.monotonic() + 5)

    assert complete
    assert (groups[0][0] if groups else None) == reason


def test_a_big_catalog_is_not_compared_all_with_all():
    """20.000 nombres que empiezan igual: todos contra todos serían 200 millones de parejas."""
    letters = "abcdefghij"
    names = [(str(n), "Camiseta algodon " + "".join(letters[int(d)] * 2 for d in f"{n:05}")) for n in range(20_000)]
    started = time.monotonic()

    groups, complete = similar_names([*names, ("repe", "CAMISETA ALGODON aabbccddee")], started + 30)

    assert complete and time.monotonic() - started < 15
    assert (Reason.SAME_NAME, ["1234", "repe"]) in groups
