"""Datos de las pruebas de punta a punta (T34): frontend/e2e/seed.json."""

import json
import uuid
from pathlib import Path

import pytest

from app.models import Company, Role
from app.services import auth
from app.services.access import AccessDenied, require_access
from app.services.e2e_seed import seed_e2e_data

pytestmark = pytest.mark.db

SEED_FILE = Path(__file__).resolve().parents[3] / "frontend" / "e2e" / "seed.json"


@pytest.fixture
def seed():
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))


def test_every_user_can_log_in_with_the_seed_password(db, seed):
    seed_e2e_data(db, seed)

    for user in seed["users"]:
        logged = auth.login(db, email=user["email"], password=seed["password"]).user
        assert logged.display_name == user["display_name"]


def test_every_user_owns_their_company_with_its_fixed_id(db, seed):
    seed_e2e_data(db, seed)

    for user in seed["users"]:
        logged = auth.login(db, email=user["email"], password=seed["password"]).user
        company_id = uuid.UUID(user["company"]["id"])
        assert require_access(db, user_id=logged.id, company_id=company_id).role == Role.OWNER
        company = db.get(Company, company_id)
        assert (company.name, company.timezone) == (user["company"]["name"],
                                                     user["company"]["timezone"])


def test_users_have_no_access_to_each_others_company(db, seed):
    seed_e2e_data(db, seed)
    for user in seed["users"]:
        logged = auth.login(db, email=user["email"], password=seed["password"]).user
        for other in seed["users"]:
            if other is not user:
                with pytest.raises(AccessDenied):
                    require_access(db, user_id=logged.id, company_id=uuid.UUID(other["company"]["id"]))
