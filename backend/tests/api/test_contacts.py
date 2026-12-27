"""Listas de correos para Mailchimp y Klaviyo (IMPROVEMENTS.md, mejora 43; D107).

El correo es un dato personal: además de qué lleva el archivo, aquí se comprueba quién puede
descargarlo y que no sale en ningún otro sitio. Todos son inventados.
"""

import itertools
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import update

from app.models import BatchStatus, CompanyMembership, Role
from app.services.access import AFTER_TRIAL, Permission

pytestmark = pytest.mark.db

MADRID = ZoneInfo("Europe/Madrid")
END = date(2025, 12, 31)
YEAR = {"currency": "EUR", "date_from": "2025-01-01", "date_to": "2025-12-31"}


@pytest.fixture
def company(make_company):
    return make_company("Tienda Centro")


@pytest.fixture
def sell(db, company, make_batch, make_line):
    """Una venta por día indicado, contado hacia atrás desde el último con ventas."""
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    rows = itertools.count(2)

    def add(customer, *ago, amount="10.00", email=None, **extra):
        for days in ago:
            row, day = next(rows), END - timedelta(days=days)
            make_line(extra.pop("batch", batch), row=row, amount=Decimal(amount),
                      customer_ref=customer, customer_email=email,
                      transaction_date=datetime(day.year, day.month, day.day, 12, tzinfo=MADRID),
                      **{"document_id": f"F{row}", "currency": "EUR"} | extra)
    add(None, 0)            # Hasta aquí se cuentan los días.
    return add


@pytest.fixture
def get(client, company):
    def ask(path, status=200, **params):
        response = client.get(f"/companies/{company.id}/{path}", params=params)
        assert response.status_code == status, response.text
        return response
    return ask


@pytest.fixture
def admin(dev_user, company, join):
    join(dev_user, company, Role.ADMIN)


def test_the_customers_that_are_being_lost(admin, sell, get):
    # Compraban cada 10 días y llevan 60 sin venir. Ana cambió de correo; Luis no tiene.
    sell("ana", 80, 70, email="vieja@example.com")
    sell("ana", 60, email="ana@example.com")
    sell("luis", 80, 70, 60)
    sell("eva", 80, 70, 60, email="eva@example.com")
    sell("fiel", 20, 10, 0, email="fiel@example.com")       # No se está perdiendo.
    lost = {"currency": "EUR"}

    assert get("customers/lapsing/contacts", **lost).json() == {
        "customers": 3, "with_email": 2, "without_email": 1, "addresses": 2}
    file = get("customers/lapsing/contacts/export", format="mailchimp", **lost)
    assert file.content == b"Email Address\r\nana@example.com\r\neva@example.com\r\n"
    assert file.headers["content-type"] == "text/csv; charset=utf-8"
    assert file.headers["cache-control"] == "no-store"
    assert 'filename="tienda-centro_correos_mailchimp_se-estan-perdiendo_' in (
        file.headers["content-disposition"])
    file = get("customers/lapsing/contacts/export", format="klaviyo", **lost)
    assert file.content == b"Email\r\nana@example.com\r\neva@example.com\r\n"


def test_the_latest_email_is_that_of_any_sale(admin, sell, get):
    """La última compra sin correo no borra el que ya se sabía, y vale el de otra moneda."""
    sell("ana", 80, email="vieja@example.com")
    sell("ana", 70, email="nueva@example.com", currency="GBP")
    sell("ana", 75, 65, 60)

    file = get("customers/lapsing/contacts/export", currency="EUR")

    assert file.content == b"Email Address\r\nnueva@example.com\r\n"


def test_each_segment_and_a_shared_email(admin, sell, get):
    for n in range(12):
        sell(f"c{n}", *range(n % 4 * 30, n % 4 * 30 + 2 + n), amount=f"{10 * (n + 1)}.00",
             email="familia@example.com" if n < 2 else f"c{n}@example.com")

    everyone = get("segments/contacts", **YEAR).json()
    # Dos clientes comparten correo: el archivo lo lleva una vez.
    assert everyone == {"customers": 12, "with_email": 12, "without_email": 0, "addresses": 11}
    seen = set()
    for number in range(1, 5):
        members = get("segments/customers", segment=number, **YEAR).json()["items"]
        expected = {"familia@example.com" if m["customer_ref"] in ("c0", "c1")
                    else f"{m['customer_ref']}@example.com" for m in members}
        file = get("segments/contacts/export", segment=number, **YEAR)
        assert set(file.text.split()[2:]) == expected       # Tras «Email Address».
        assert f"_segmento-{number}_" in file.headers["content-disposition"]
        seen |= expected
    assert len(seen) == 11
    assert "segmento" in get("segments/contacts", status=422, segment=9, **YEAR).json()["detail"]


@pytest.mark.parametrize("role", [Role.ANALYST, Role.READER])
def test_only_owners_and_admins(db, dev_user, company, join, sell, get, role):
    sell("ana", 80, 70, 60, email="ana@example.com")
    join(dev_user, company, Role.OWNER)
    counts = [("customers/lapsing/contacts", {"currency": "EUR"}), ("segments/contacts", YEAR)]
    for path, params in counts:
        get(path, **params)         # Deja la respuesta guardada: el permiso va antes.
    db.execute(update(CompanyMembership).values(role=role)
               .where(CompanyMembership.user_id == dev_user.id))

    for path, params in counts:
        for asked in (path, f"{path}/export"):
            detail = get(asked, status=403, **params).json()["detail"]
            assert "descargar los correos de los clientes" in detail


def test_after_the_trial_they_can_still_be_downloaded():
    assert Permission.EXPORT_CONTACTS in AFTER_TRIAL


def test_the_email_is_nowhere_else(admin, sell, get, caplog):
    sell("ana", 80, 70, 60, email="secreto@example.com")
    sell("luis", 80, 70, 60, email="otro@example.com")
    ficha = YEAR | {"customer": "ana"}

    answers = [
        get("customers/lapsing", currency="EUR"), get("customers/lapsing/contacts", currency="EUR"),
        get("customers/detail", **ficha), get("customers/documents", **ficha),
        get("rfm/customers", **YEAR), get("segments/customers", **YEAR),
        get("segments/customers/export", **YEAR), get("orders", number="F3"),
        get("search", q="secreto"), get("search", q="ana")]
    get("customers/lapsing/contacts/export", currency="EUR")

    assert all("secreto" not in answer.text.replace('"q":"secreto"', "") for answer in answers)
    assert "example.com" not in caplog.text


def test_a_pending_batch_gives_no_emails(db, admin, company, sell, make_batch, get):
    sell("ana", 80, 70, 60)
    pending = make_batch(company)
    sell("ana", 50, email="ana@example.com", batch=pending)

    assert get("customers/lapsing/contacts", currency="EUR").json()["with_email"] == 0
