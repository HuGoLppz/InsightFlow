"""Conectar una tienda y traer sus pedidos (D141), con una tienda de mentira."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import func, select

from app.api.connections import get_shop_clients
from app.core.config import get_settings
from app.models import (BatchStatus, CompanyMembership, ImportBatch, ImportedLine, MergedCode, Role, SalesBucket,
                        ShopConnection)
from app.services.shops.connections import sync_next
from app.services.shops.http import Problem, ShopError
from app.services.shops.rows import Order
from app.worker import work_once

pytestmark = pytest.mark.db
NOW = datetime(2026, 11, 20, 9, tzinfo=timezone.utc)
KEY = Fernet.generate_key()
DATA = {"platform": "woocommerce", "address": "https://tienda.example.com/", "key": "ck_1", "secret": "cs_muy_secreto",
        "orders_since": "2026-11-01"}


class FakeShop:
    def __init__(self):
        self.orders_, self.problem, self.asked = {}, None, []

    def __call__(self, address, credentials):
        self.credentials = credentials
        return self

    def check(self):
        if self.problem:
            raise ShopError(self.problem)

    def put(self, number, amount, modified, status="completed"):
        order = Order(number, modified, {"document_id": number, "transaction_date": datetime(2026, 11, 2, tzinfo=timezone.utc),
                                         "status": status, "currency": "EUR", "customer_ref": "C1", "customer_name": "Ana"})
        order.add(1, Decimal(amount), Decimal(0), product_ref="A", quantity=Decimal(1))
        self.orders_[number] = order

    def orders(self, *, since, after):
        self.check()
        self.asked.append(after)
        yield from sorted((o for o in self.orders_.values() if after is None or o.modified >= after),
                          key=lambda o: o.modified)


@pytest.fixture
def shop():
    return FakeShop()


@pytest.fixture
def world(db, client, dev_user, make_company, join, shop, tmp_path, monkeypatch):
    company = make_company()
    join(dev_user, company, Role.OWNER)
    db.commit()
    monkeypatch.setattr(get_settings(), "connections_key", SecretStr(KEY.decode()))
    client.app.dependency_overrides[get_shop_clients] = lambda: {"woocommerce": shop, "shopify": shop}

    class World:
        url = f"/companies/{company.id}/connections"
        storage = tmp_path / "storage"

        def sync(self, now=NOW):
            db.execute(ShopConnection.__table__.update().values(next_run_at=now))
            db.commit()
            sync_next(db, storage=self.storage, cipher=Fernet(KEY), now=now, clients={"woocommerce": shop})
            while work_once(db, storage=self.storage):
                pass
            db.expire_all()
            return self.batches()

        def batches(self):
            return list(db.scalars(select(ImportBatch).order_by(ImportBatch.created_at, ImportBatch.id)))

        def sales(self):
            """Lo que cuenta, por las líneas y por los totales ya sumados."""
            confirmed = select(ImportBatch.id).where(ImportBatch.status == BatchStatus.CONFIRMED)
            lines = db.scalar(select(func.sum(ImportedLine.amount)).where(ImportedLine.import_batch_id.in_(confirmed),
                                                                         ImportedLine.line_type == "sale"))
            assert lines == db.scalar(select(func.sum(SalesBucket.net_amount)).where(SalesBucket.import_batch_id.in_(confirmed)))
            return lines

    world = World()
    world.company = company
    yield world
    client.app.dependency_overrides.pop(get_shop_clients, None)


def test_the_key_is_checked_kept_encrypted_and_never_shown(world, client, db, shop):
    response = client.post(world.url, json=DATA)

    assert response.status_code == 201, response.text
    assert response.json()["address"] == "tienda.example.com"
    assert "cs_muy_secreto" not in response.text + client.get(world.url).text
    stored = db.scalar(select(ShopConnection.credentials))
    assert "cs_muy_secreto" not in stored
    assert shop.credentials["secret"] == "cs_muy_secreto"


def test_a_key_the_shop_refuses_is_not_kept(world, client, shop):
    shop.problem = Problem.CREDENTIALS
    response = client.post(world.url, json=DATA)
    assert response.status_code == 409
    assert "no acepta esa clave" in response.json()["detail"]
    assert client.get(world.url).json() == {"available": True, "items": []}


def test_an_invalid_address_is_explained(world, client):
    assert client.post(world.url, json=DATA | {"address": "http://tienda.com"}).status_code == 422
    assert client.post(world.url, json=DATA | {"platform": "shopify"}).status_code == 422


def test_without_the_key_of_the_installation_it_is_not_offered(world, client, monkeypatch):
    monkeypatch.setattr(get_settings(), "connections_key", None)
    assert client.get(world.url).json()["available"] is False
    assert client.post(world.url, json=DATA).status_code == 409


def test_only_who_manages_the_company_connects_shops(world, client, db):
    db.query(CompanyMembership).update({"role": Role.ANALYST})
    db.commit()
    assert client.get(world.url).status_code == 403
    assert client.post(world.url, json=DATA).status_code == 403


def test_the_first_load_is_reviewed_and_a_changed_order_replaces_the_old_one(world, client, db, shop):
    client.post(world.url, json=DATA)
    shop.put("1", "10", NOW - timedelta(days=3))
    shop.put("2", "20", NOW - timedelta(days=2))

    (first,) = world.sync()
    assert (first.status, first.review_reason) == (BatchStatus.PENDING_REVIEW, "first_load")
    assert client.get(world.url).json()["items"][0]["waiting_batch"] == str(first.id)

    # Sin revisarla no se trae otra.
    shop.put("3", "40", NOW)
    assert len(world.sync(NOW + timedelta(hours=1))) == 1

    # Se confirma por la API, que trabaja con el rol sin privilegios.
    url = f"/companies/{world.company.id}/imports/{first.id}/confirm"
    assert client.post(url).status_code == 200
    shop.put("2", "15", NOW + timedelta(hours=2))

    first, second = world.sync(NOW + timedelta(days=1))

    assert (second.status, second.auto_confirmed) == (BatchStatus.CONFIRMED, True)
    assert world.sales() == Decimal(10 + 15 + 40)
    assert first.summary["rows_imported"] == 1


def test_confirming_by_hand_also_replaces(world, client, db, shop):
    """La sustitución, con el rol de la API."""
    client.post(world.url, json=DATA)
    shop.put("1", "10", NOW - timedelta(days=3))
    (first,) = world.sync()
    base = f"/companies/{world.company.id}/imports"
    client.post(f"{base}/{first.id}/confirm")
    id_ = client.get(world.url).json()["items"][0]["id"]
    assert client.post(f"{world.url}/{id_}/fetch", params={"everything": True}).status_code == 200
    shop.put("1", "12", NOW)
    db.query(CompanyMembership).update({"role": Role.ADMIN})
    _, second = world.sync(NOW + timedelta(days=1))
    assert second.status is BatchStatus.CONFIRMED
    assert world.sales() == Decimal(12)


def test_an_order_cancelled_later_stops_being_a_sale(world, client, shop):
    client.post(world.url, json=DATA)
    shop.put("1", "10", NOW - timedelta(days=3))
    shop.put("2", "20", NOW - timedelta(days=3))
    (first,) = world.sync()
    client.post(f"/companies/{world.company.id}/imports/{first.id}/confirm")
    shop.put("1", "10", NOW, status="cancelled")
    world.sync(NOW + timedelta(days=1))
    assert world.sales() == Decimal(20)


def test_nothing_new_makes_no_load(world, client, shop):
    client.post(world.url, json=DATA)
    shop.put("1", "10", NOW - timedelta(days=3))
    (first,) = world.sync()
    client.post(f"/companies/{world.company.id}/imports/{first.id}/confirm")
    assert len(world.sync(NOW + timedelta(days=1))) == 1
    assert client.get(world.url).json()["items"][0]["last_ok_at"] is not None


def test_a_failure_is_said_and_tried_again(world, client, db, shop):
    client.post(world.url, json=DATA)
    shop.problem = Problem.UNREACHABLE
    assert world.sync() == []
    (item,) = client.get(world.url).json()["items"]
    assert item["problem"] == "unreachable"
    assert datetime.fromisoformat(item["next_run_at"]) == NOW + timedelta(hours=1)
    shop.problem = None
    world.sync(NOW + timedelta(hours=1))
    assert client.get(world.url).json()["items"][0]["problem"] is None


def test_disconnecting_forgets_the_key_and_keeps_the_sales(world, client, db, shop):
    id_ = client.post(world.url, json=DATA).json()["id"]
    shop.put("1", "10", NOW)
    (first,) = world.sync()
    client.post(f"/companies/{world.company.id}/imports/{first.id}/confirm")
    assert client.delete(f"{world.url}/{id_}").status_code == 204
    db.expire_all()
    assert world.sales() == Decimal(10)
    assert db.scalar(select(func.count()).select_from(ShopConnection)) == 0


def test_the_name_of_the_customer_is_asked_apart(world, client, db, shop):
    client.post(world.url, json=DATA)
    shop.put("1", "10", NOW)
    (first,) = world.sync()
    url = f"/companies/{world.company.id}/customer-names"
    assert client.post(url, json={"customers": ["C1"]}).json() == {"names": {}}       # Aún sin confirmar.
    client.post(f"/companies/{world.company.id}/imports/{first.id}/confirm")
    assert client.post(url, json={"customers": ["C1", "otro"]}).json() == {"names": {"C1": "Ana"}}
    db.add(MergedCode(company_id=world.company.id, kind="customer", code="C1", main_code="P", joined_to="P"))
    db.commit()
    assert client.post(url, json={"customers": ["P"]}).json() == {"names": {"P": "Ana"}}      # D118.
