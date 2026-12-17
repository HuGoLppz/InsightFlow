"""Cliente de la API para los tests.

Las peticiones usan la sesión del test (`db`), así que todo lo que hagan se
deshace al terminar, igual que en los tests de base de datos.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_session, get_storage
from app.core.config import get_settings
from app.db.tenancy import leave_company
from app.main import create_app
from app.models import CompanyMembership, Role, User


@pytest.fixture
def storage(tmp_path):
    """Carpeta de archivos originales de los tests, en lugar de storage/."""
    return tmp_path / "storage"


@pytest.fixture
def client(db, storage):
    def shared_session():
        # Al acabar la petición, el test sigue con la sesión: sale de la empresa en
        # la que la petición entró, como haría el cierre de la sesión (tarea E11).
        # También si la petición termina en error (404, 409…).
        try:
            yield db
        finally:
            leave_company(db)

    app = create_app()
    app.dependency_overrides[get_session] = shared_session
    app.dependency_overrides[get_storage] = lambda: storage
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def dev_user(db) -> User:
    """El usuario de desarrollo de .env (D21), como lo crearía el script de arranque."""
    user = User(email=get_settings().dev_user_email, display_name="Usuario de desarrollo")
    db.add(user)
    db.flush()
    return user


@pytest.fixture
def join(db):
    """Da al usuario un rol en una empresa."""
    def add(user: User, company, role: Role = Role.OWNER) -> None:
        db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=role))
        db.flush()
    return add
