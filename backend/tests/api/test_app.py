"""Esqueleto de la API (tarea 3.1, D21)."""

import uuid

import pytest
from sqlalchemy import func, select

from app.models import Company, CompanyMembership, Role, User
from app.services.dev_seed import seed_dev_data

pytestmark = pytest.mark.db


def test_health_checks_the_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "ok"


def test_the_api_is_documented_with_openapi(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "InsightFlow"
    assert "/companies/{company_id}" in schema["paths"]


# --- Usuario actual y acceso a una empresa -----------------------------------

def test_a_member_sees_the_company_and_their_role(client, dev_user, make_company, join):
    company = make_company("Tienda Centro")
    join(dev_user, company, Role.ANALYST)

    response = client.get(f"/companies/{company.id}")
    assert response.status_code == 200
    assert response.json() == {"id": str(company.id), "name": "Tienda Centro",
                               "timezone": "Europe/Madrid", "role": "analyst"}


def test_a_foreign_company_looks_exactly_like_an_unknown_one(client, dev_user, make_company):
    # 404 en ambos casos y el mismo mensaje: no se revela qué empresas existen.
    foreign = client.get(f"/companies/{make_company('Ajena').id}")
    unknown = client.get(f"/companies/{uuid.uuid7()}")

    assert foreign.status_code == unknown.status_code == 404
    assert foreign.json() == unknown.json()


def test_an_invalid_company_id_is_a_validation_error(client, dev_user):
    assert client.get("/companies/no-es-un-uuid").status_code == 422


def test_without_the_dev_user_the_api_explains_how_to_create_it(client, make_company):
    # D21: la API actúa como el usuario de .env; si no existe, lo dice en vez de fallar a ciegas.
    response = client.get(f"/companies/{make_company().id}")
    assert response.status_code == 503
    assert "seed_dev" in response.json()["detail"]


# --- Datos de desarrollo -----------------------------------------------------

def test_seed_creates_the_dev_user_and_a_demo_company_they_own(db):
    result = seed_dev_data(db, email="dev@example.com")

    user = db.scalar(select(User).where(User.email == "dev@example.com"))
    membership = db.get(CompanyMembership, (result.company_id, user.id))
    assert membership.role is Role.OWNER
    assert db.get(Company, result.company_id).name == "Empresa de demostración"


def test_seed_can_run_twice_without_duplicating_anything(db):
    first = seed_dev_data(db, email="dev@example.com")
    second = seed_dev_data(db, email="dev@example.com")

    assert second == first
    assert db.scalar(select(func.count()).select_from(User)) == 1
    assert db.scalar(select(func.count()).select_from(Company)) == 1
