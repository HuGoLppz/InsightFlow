"""Plantillas de tiendas online por la API y la base de datos (mejora 20, D97).

Cifras del Shopify inventado, calculadas a mano en tests/services/imports/test_shop_templates.py.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import Role, SalesLine
from app.services import indicators
from app.services.imports.inspection import inspect_file
from app.services.imports.persistence import save_import

pytestmark = pytest.mark.db

SHOPIFY = Path(__file__).resolve().parents[1] / "fixtures" / "shopify_pedidos.csv"


@pytest.fixture
def company(dev_user, make_company, join):
    company = make_company("Tienda")
    join(dev_user, company, Role.OWNER)
    return company


def test_the_order_amounts_are_saved_and_counted(db, company, access_to, tmp_path):
    owner = access_to(company)
    profile = next(t for t in inspect_file(SHOPIFY).templates if t.key == "shopify").definition

    saved = save_import(db, access=owner, storage=tmp_path, path=SHOPIFY, profile=profile)

    assert db.scalar(select(func.count()).select_from(SalesLine)
                     .where(SalesLine.import_batch_id == saved.batch.id)) == 12
    panel = indicators.summary(db, access=owner, date_from=date(2026, 3, 1),
                               date_to=date(2026, 3, 31))
    euros, = panel.current.by_currency
    assert euros.net_sales.value == Decimal("51")
    assert euros.orders.value == 3


def test_the_templates_say_how_to_get_the_file(client, company):
    templates = {t["key"]: t for t in client.get("/profile-templates").json()}

    assert set(templates) == {"online_retail", "prestashop", "shopify", "tpv_tienda", "woocommerce"}
    assert templates["shopify"]["guide"]["untested"] is True
    assert 2 <= len(templates["woocommerce"]["guide"]["steps"]) <= 3
    assert any("productos" in m for m in templates["prestashop"]["guide"]["missing"])


def test_inspecting_a_file_proposes_its_template(client, company):
    response = client.post(f"/companies/{company.id}/imports/inspect",
                           files={"file": ("orders.csv", SHOPIFY.read_bytes(), "text/csv")})

    assert response.status_code == 200, response.text
    fits = [t for t in response.json()["templates"] if t["fits"]]
    assert [t["key"] for t in fits] == ["shopify"]
    assert fits[0]["definition"]["columns"]["order_refund"] == "Refunded Amount"
