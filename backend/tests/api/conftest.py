"""Cliente de la API para los tests.

Las peticiones usan la sesión del test (`db`), así que todo lo que hagan se
deshace al terminar, igual que en los tests de base de datos.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_mailer, get_session, get_storage
from app.core.config import get_settings
from app.db.tenancy import leave_company
from app.main import create_app
from app.models import CompanyMembership, Role, User
from app.services import auth
from app.services.mail import Mail, MailError


@pytest.fixture
def storage(tmp_path):
    """Carpeta de archivos originales de los tests, en lugar de storage/."""
    return tmp_path / "storage"


class FakeMailer:
    """Guarda los correos en vez de enviarlos; con `fail`, como un servidor caído."""

    def __init__(self) -> None:
        self.sent: list[Mail] = []
        self.fail = False

    def send(self, mail: Mail) -> None:
        if self.fail:
            raise MailError("el servidor de correo no responde")
        self.sent.append(mail)


@pytest.fixture
def mailer() -> FakeMailer:
    return FakeMailer()


@pytest.fixture
def outbox(mailer) -> list[Mail]:
    """Los correos que ha enviado la API."""
    return mailer.sent


@pytest.fixture
def no_mail(client) -> None:
    """Una instalación sin servidor de correo."""
    client.app.dependency_overrides[get_mailer] = lambda: None


@pytest.fixture
def client(db, storage, mailer):
    def shared_session():
        # Al acabar la petición, el test sigue con la sesión: sale de la empresa en
        # la que la petición entró, como haría el cierre de la sesión (tarea E11).
        # También si la petición termina en error (404, 409…).
        try:
            yield db
        finally:
            if not db.is_active:        # Falló al guardar: cerrarla también lo desharía.
                db.rollback()
            leave_company(db)

    app = create_app()
    app.dependency_overrides[get_session] = shared_session
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_mailer] = lambda: mailer
    with TestClient(app) as test_client:
        yield test_client


DEV_PASSWORD = "contraseña-de-los-tests"


@pytest.fixture
def dev_user(db, client) -> User:
    """El usuario de desarrollo de .env, con su sesión iniciada en `client` (D33).

    Entra de verdad, por el endpoint de login: los tests de la API trabajan con una
    sesión como la del navegador."""
    user = auth.create_user(db, email=get_settings().dev_user_email,
                            display_name="Usuario de desarrollo", password=DEV_PASSWORD)
    response = client.post("/auth/login", json={"email": user.email, "password": DEV_PASSWORD})
    assert response.status_code == 200, response.text
    return user


@pytest.fixture
def join(db):
    """Da al usuario un rol en una empresa."""
    def add(user: User, company, role: Role = Role.OWNER) -> None:
        db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=role))
        db.flush()
    return add
