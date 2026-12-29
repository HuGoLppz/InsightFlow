"""Objetivos de ventas netas por mes y moneda (mejora 5, D89). Importes calculados a mano."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import update

from app.models import BatchStatus, ImportBatch, Role
from app.services.imports.canonical import LineType

pytestmark = pytest.mark.db


def _at(month: int, day: int) -> datetime:
    return datetime(2026, month, day, 12, tzinfo=timezone.utc)


@pytest.fixture
def company(db, dev_user, make_company, join, make_batch, make_line):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    batch = make_batch(company)
    batch.status = BatchStatus.CONFIRMED
    batch.confirmed_at = datetime.now(timezone.utc)
    lines = [(_at(10, 31), "999", LineType.SALE, "EUR"),
             (_at(11, 5), "300", LineType.SALE, "EUR"),
             (_at(11, 20), "200", LineType.SALE, "EUR"),
             (_at(11, 21), "-50", LineType.RETURN, "EUR"),
             (_at(11, 8), "80", LineType.SALE, "GBP")]
    for row, (moment, amount, kind, currency) in enumerate(lines, start=2):
        make_line(batch, row=row, transaction_date=moment, amount=Decimal(amount), line_type=kind,
                  currency=currency, document_id=f"D-{row}", quantity=Decimal(1))
    db.flush()
    return company


def _put(client, company, currency="EUR", year=2026, **months):
    amounts = [months.get(f"m{m}") for m in range(1, 13)]
    return client.put(f"/companies/{company.id}/targets",
                      json={"year": year, "currency": currency, "amounts": amounts})


def _progress(client, company, **params):
    response = client.get(f"/companies/{company.id}/targets/progress", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_a_year_is_saved_and_read_back_with_the_currencies_of_the_company(client, company):
    assert _put(client, company, m10="500", m11="1000.50").status_code == 200

    year = client.get(f"/companies/{company.id}/targets", params={"year": 2026}).json()
    assert year["year"] == 2026
    assert year["currencies"] == ["EUR", "GBP"]
    assert [(t["month"], t["currency"], t["amount"]) for t in year["targets"]] == [
        (10, "EUR", "500.00"), (11, "EUR", "1000.50")]


def test_without_a_year_it_gives_the_one_of_the_last_day_with_sales(client, company):
    assert client.get(f"/companies/{company.id}/targets").json()["year"] == 2026


def test_saving_again_replaces_that_year_and_currency_only(client, company):
    _put(client, company, m10="500", m11="1000")
    _put(client, company, currency="GBP", m11="70")
    _put(client, company, year=2027, m1="10")
    _put(client, company, m11="1200")       # Sin octubre: se borra.

    year = client.get(f"/companies/{company.id}/targets", params={"year": 2026}).json()
    assert [(t["month"], t["currency"], t["amount"]) for t in year["targets"]] == [
        (11, "EUR", "1200.00"), (11, "GBP", "70.00")]


def test_the_month_in_progress_is_the_one_of_the_last_day_with_sales(client, company):
    _put(client, company, m11="1000", m12="5000")
    # Ventas netas de noviembre en euros: 300 + 200 − 50 = 450.
    progress = _progress(client, company)

    assert progress["month"] == "2026-11-01"
    assert progress["last_day"] == "2026-11-21"
    assert progress["items"] == [{"currency": "EUR", "target": "1000.00", "net_sales": "450.0000",
                                  "percent": "45.0", "remaining": "550.0000", "excess": "0",
                                  # Sin noviembre de 2025, por días: 1.000 × 21 / 30.
                                  "pace": {"expected": "700.00", "difference": "-250.00",
                                           "share_pct": "70.0", "method": "days"}}]


def _last_year(db, company, make_batch, make_line, *sales):
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, (month, day, amount) in enumerate(sales, start=2):
        make_line(batch, row=row, transaction_date=datetime(2025, month, day, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), line_type=LineType.SALE, currency="EUR", document_id=f"A-{row}",
                  quantity=Decimal(1))
    db.flush()


def _pace(client, company, **params):
    pace = _progress(client, company, **params)["items"][0]["pace"]
    return pace and (Decimal(pace["expected"]), Decimal(pace["difference"]), pace["method"])


def test_the_pace_is_the_share_of_the_month_sold_last_year_by_the_same_day(
        client, db, company, make_batch, make_line):
    """D127. En noviembre de 2025, 300 de 750 hasta el día 21: el 40 %."""
    _put(client, company, m11="1000", m10="999")
    _last_year(db, company, make_batch, make_line, (10, 31, "5"), (11, 21, "300"), (11, 22, "450"))
    assert _pace(client, company) == (400, 50, "last_year")
    # Un mes acabado: tocaba el objetivo entero.
    assert _pace(client, company, month="2026-10-01")[0] == 999


def test_a_month_of_last_year_that_is_not_whole_in_the_data_is_not_used(
        client, db, company, make_batch, make_line):
    _put(client, company, m11="1000")
    _last_year(db, company, make_batch, make_line, (11, 2, "300"))
    assert _pace(client, company) == (700, -250, "days")


def test_a_month_that_has_not_started_has_no_pace(client, company):
    _put(client, company, m12="1000")
    assert _pace(client, company, month="2026-12-01") is None


def test_a_target_that_is_passed_says_by_how_much(client, company):
    _put(client, company, currency="GBP", m11="50")
    item = _progress(client, company)["items"][0]
    assert (Decimal(item["percent"]), Decimal(item["remaining"]), Decimal(item["excess"])) == (
        160, 0, 30)


def test_any_month_can_be_asked_for_and_a_month_without_target_has_nothing(client, company):
    _put(client, company, m10="1998")
    assert _progress(client, company)["items"] == []        # Noviembre, el mes en curso.
    october = _progress(client, company, month="2026-10-15")
    assert (october["month"], Decimal(october["items"][0]["percent"])) == ("2026-10-01", 50)


def test_a_currency_with_a_target_and_no_sales_has_zero(client, company):
    _put(client, company, currency="USD", m11="10")
    item = _progress(client, company)["items"][0]
    assert (Decimal(item["net_sales"]), Decimal(item["percent"]), Decimal(item["remaining"])) == (0, 0, 10)


def test_without_sales_there_is_no_month_in_progress(client, dev_user, make_company, join):
    empty = make_company("Vacía")
    join(dev_user, empty, Role.OWNER)
    assert _progress(client, empty) == {"month": None, "last_day": None, "items": [], "places": []}


@pytest.mark.parametrize("body", [
    {"year": 2026, "currency": "eur", "amounts": [None] * 12},
    {"year": 2026, "currency": "EUR", "amounts": [None] * 11},
    {"year": 2026, "currency": "EUR", "amounts": ["0"] + [None] * 11},
    {"year": 2026, "currency": "EUR", "amounts": ["1.001"] + [None] * 11},
])
def test_an_amount_or_currency_that_makes_no_sense_is_rejected(client, company, body):
    assert client.put(f"/companies/{company.id}/targets", json=body).status_code == 422


@pytest.mark.parametrize(("role", "status"), [(Role.ADMIN, 200), (Role.ANALYST, 403),
                                              (Role.READER, 403)])
def test_only_owners_and_admins_set_targets_and_everybody_sees_them(
        client, db, dev_user, make_company, join, role, status):
    company = make_company()
    join(dev_user, company, role)
    assert _put(client, company, m1="10").status_code == status
    assert client.get(f"/companies/{company.id}/targets", params={"year": 2026}).status_code == 200


# --- Por tienda y vendedor (D122) --------------------------------------------------

@pytest.fixture
def shops(db, dev_user, make_company, join, make_batch, make_line):
    """Noviembre: Centro 300 − 50 (V-01), Norte 200 (V-02) y 40 sin tienda ni vendedor."""
    company = make_company()
    join(dev_user, company, Role.OWNER)
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    batch.profile_snapshot = batch.profile_snapshot | {
        "columns": {"store": "Tienda", "seller": "Vendedor"}}
    lines = [("300", LineType.SALE, "Centro", "V-01"), ("-50", LineType.RETURN, "centro", "V-01"),
             ("200", LineType.SALE, "Norte", "V-02"), ("40", LineType.SALE, None, None)]
    for row, (amount, kind, store, seller) in enumerate(lines, start=2):
        make_line(batch, row=row, transaction_date=_at(11, 5), amount=Decimal(amount), line_type=kind,
                  currency="EUR", document_id=f"D-{row}", quantity=Decimal(1), store=store,
                  seller=seller)
    db.flush()
    return company


def _put_of(client, company, scope, key, currency="EUR", **months):
    return client.put(f"/companies/{company.id}/targets", json={
        "year": 2026, "currency": currency, "scope": scope, "key": key,
        "amounts": [months.get(f"m{m}") for m in range(1, 13)]})


def _year(client, company, **params):
    return client.get(f"/companies/{company.id}/targets", params={"year": 2026} | params).json()


def test_each_store_and_seller_has_its_own_targets(client, shops):
    _put(client, shops, m11="1000")
    saved = _put_of(client, shops, "store", "label:centro", m11="500")
    assert saved.status_code == 200, saved.text
    _put_of(client, shops, "seller", "label:v-02", m11="100")

    assert [t["amount"] for t in saved.json()["targets"]] == ["500.00"]     # Los de lo guardado.
    assert [t["amount"] for t in _year(client, shops)["targets"]] == ["1000.00"]
    assert [t["amount"] for t in _year(client, shops, scope="seller", key="label:v-02")["targets"]
            ] == ["100.00"]
    assert _year(client, shops, scope="store", key="label:norte")["targets"] == []


def test_the_year_says_who_can_have_targets_and_what_they_add_up_to(client, shops):
    _put(client, shops, m10="100", m11="1000")
    _put_of(client, shops, "store", "label:centro", m10="50", m11="500")
    _put_of(client, shops, "store", "label:norte", m11="300")
    year = _year(client, shops)

    assert [(p["scope"], p["key"], p["name"], p["has_targets"]) for p in year["places"]] == [
        ("store", "label:centro", "Centro", True), ("store", "label:norte", "Norte", True),
        ("seller", "label:v-01", "V-01", False), ("seller", "label:v-02", "V-02", False)]
    assert year["totals"] == [{"currency": "EUR", "company": "1100.00", "stores": "850.00",
                               "sellers": None}]


def test_the_month_compares_each_one_with_its_own_sales(client, shops):
    _put(client, shops, m11="1000")
    _put_of(client, shops, "store", "label:centro", m11="500")
    _put_of(client, shops, "store", "label:norte", m11="160")
    _put_of(client, shops, "seller", "label:v-01", m11="1000")
    progress = _progress(client, shops)

    # La empresa, con todo: 300 − 50 + 200 + 40.
    assert [Decimal(i["net_sales"]) for i in progress["items"]] == [490]
    assert [(p["scope"], p["name"], Decimal(p["net_sales"]), Decimal(p["percent"]))
            for p in progress["places"]] == [
        ("store", "Centro", 250, 50), ("store", "Norte", 200, 125), ("seller", "V-01", 250, 25)]


def test_the_places_show_without_a_target_for_the_company(client, shops):
    _put_of(client, shops, "store", "label:centro", m11="500")
    progress = _progress(client, shops)
    assert (progress["items"], len(progress["places"])) == ([], 1)


def test_a_store_whose_sales_are_gone_keeps_its_target_and_it_can_be_removed(client, db, shops):
    _put_of(client, shops, "store", "label:centro", m11="500")
    db.execute(update(ImportBatch).where(ImportBatch.company_id == shops.id)
               .values(status=BatchStatus.REVERTED, reverted_at=datetime.now(timezone.utc)))
    places = _year(client, shops)["places"]
    assert [(p["key"], p["name"], p["has_targets"]) for p in places] == [("label:centro", "centro", True)]
    assert _put_of(client, shops, "store", "label:centro").status_code == 200
    assert _year(client, shops)["places"] == []


@pytest.mark.parametrize(("scope", "key"), [
    ("store", None), ("store", "none"), ("store", "label:"), ("store", "label:no existe"),
    ("company", "label:centro"), ("country", "ES")])
def test_a_target_of_something_that_does_not_exist_is_rejected(client, shops, scope, key):
    assert _put_of(client, shops, scope, key, m1="10").status_code == 422
