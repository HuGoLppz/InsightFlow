"""Cada ruta que escribe deja su apunte en el registro de actividad, o dice por qué no (D116).

Si has añadido una ruta y falla `test_every_route_that_writes_is_listed_here`:

- **si cambia algo de una empresa:** en su servicio, `activity.record(…)` antes del commit (una
  acción nueva va en `Action`, y su texto en `frontend/src/features/settings/activity.ts`), y
  aquí un caso en LOGGED que la llame;
- **si no:** una línea en NOT_LOGGED con el motivo.
"""

from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import select

from app.models import (ActivityLog, BatchStatus, ImportProfile, Invitation, ReportSubscription, Role)
from app.api.connections import get_shop_clients
from app.core.config import get_settings
from app.services import activity, auth

from .conftest import DEV_PASSWORD
from .test_isolation import EXAMPLE_CSV, TEMPLATE

pytestmark = pytest.mark.db

_ACCOUNT = "Es de la cuenta de la persona: no cambia nada de ninguna empresa."
_READ = "No cambia nada: va por POST para no llevar el enlace o el archivo en la dirección."

NOT_LOGGED = {
    ("POST", "/mcp"): "Un asistente de IA que pregunta: solo lee (D109).",
    ("POST", "/companies/{company_id}/customer-names"): "Solo lee (D142).",
    ("POST", "/companies/{company_id}/merges/dismissals"):
        "Quita una sugerencia de la lista: ninguna cifra cambia.",
    ("POST", "/auth/login"): _ACCOUNT,
    ("POST", "/auth/login/code"): _ACCOUNT,
    ("POST", "/auth/logout"): _ACCOUNT,
    ("POST", "/auth/signup"): _ACCOUNT,
    ("POST", "/auth/signup/confirm"): _ACCOUNT,
    ("POST", "/auth/password"): _ACCOUNT,
    ("PUT", "/auth/language"): _ACCOUNT,
    ("POST", "/auth/password/forgot"): _ACCOUNT,
    ("POST", "/auth/password/reset"): _ACCOUNT,
    ("POST", "/auth/two-factor/setup"): _ACCOUNT,
    ("POST", "/auth/two-factor/enable"): _ACCOUNT,
    ("POST", "/auth/two-factor/disable"): _ACCOUNT,
    ("POST", "/companies/{company_id}/alerts/read"): "Leído es de cada persona: no cambia nada de la empresa.",
    ("POST", "/invitations/info"): _READ,
    ("POST", "/report-unsubscribe/info"): _READ,
    ("POST", "/companies/{company_id}/imports/inspect"): _READ,
    ("POST", "/companies/{company_id}/imports/overview"): _READ,
    ("POST", "/companies/{company_id}/imports/preview"): _READ,
    ("POST", "/companies/{company_id}/stock/inspect"): _READ,
    ("POST", "/companies/{company_id}/stock/preview"): _READ,
    ("DELETE", "/companies/{company_id}/example"): "El registro es de la empresa y se borra con ella.",
}


class World:
    """La empresa del usuario de desarrollo, que es su propietario, y lo que cada caso necesite."""

    def __init__(self, db, client, dev_user, make_company, make_user, join, make_batch, make_line):
        self.db, self.client, self.user, self.join = db, client, dev_user, join
        self._make_user, self._make_batch, self._make_line = make_user, make_batch, make_line
        self.company = make_company()
        join(dev_user, self.company, Role.OWNER)
        db.commit()
        self.url = f"/companies/{self.company.id}"

    def member(self, role=Role.ANALYST, email="otra@example.com"):
        user = self._make_user(email)
        self.join(user, self.company, role)
        self.db.commit()
        return user

    def profile(self) -> ImportProfile:
        profile = ImportProfile(company_id=self.company.id, name="Perfil", definition=TEMPLATE)
        self.db.add(profile)
        self.db.commit()
        return profile

    def batch(self, status):
        batch = self._make_batch(self.company, self.profile())
        batch.status = status
        if status is BatchStatus.CONFIRMED:
            batch.confirmed_at = datetime.now(timezone.utc)
        self._make_line(batch, row=2, product_ref="A-1")
        self._make_line(batch, row=3, product_ref="A-2")
        self.db.commit()
        return batch

    def invitation(self, email="nueva@example.com") -> Invitation:
        invitation = Invitation(company_id=self.company.id, email=email, role=Role.READER,
                                token_hash=auth.digest("enlace"),
                                expires_at=datetime.now(timezone.utc) + timedelta(days=7))
        self.db.add(invitation)
        self.db.commit()
        return invitation

    def post(self, path, **kwargs):
        return self.client.post(self.url + path, **kwargs)

    def created(self, path, data) -> str:
        """Lo que haga falta antes: crea algo por la API y devuelve su id."""
        response = self.post(path, json=data)
        assert response.status_code == 201, response.text
        return response.json()["id"]


NOTE = {"date_from": "2026-03-01", "date_to": "2026-03-01", "text": "Obras"}
VIEW = {"name": "Vista", "screen": "panel", "shared": True}
REPORT = {"name": "Informe", "screen": "report", "params": {"agrupar": "month", "columnas": "net_sales"}}
DELETION = {"password": DEV_PASSWORD, "name": "Empresa A"}


def _cancel_deletion(w):
    assert w.post("/deletion", json=DELETION).status_code == 202
    return w.client.delete(f"/company-deletions/{w.company.id}")


def _accept(w):
    auth.create_user(w.db, email="ana@example.com", display_name="Ana", password="la-de-ana-larga")
    w.invitation("ana@example.com")
    return w.client.post("/invitations/accept", json={"token": "enlace", "password": "la-de-ana-larga"})


def _register(w):
    w.invitation()
    return w.client.post("/invitations/register", json={
        "token": "enlace", "display_name": "Nueva", "password": "una-contraseña-larga"})


def _leave(w):
    w.member(Role.OWNER)
    return w.client.delete(w.url + "/membership")


def _delete_account(w):
    w.member(Role.OWNER)
    return w.client.post("/auth/account/delete", json={"password": DEV_PASSWORD})


def _restore(w):
    profile = w.profile()
    assert w.post(f"/profiles/{profile.id}/archive").status_code == 200
    return w.post(f"/profiles/{profile.id}/restore")


def _key(w):
    return {"name": "Caja", "profile_id": str(w.profile().id)}


def _unsubscribe(w):
    assert w.client.put(w.url + "/report-subscription", json={"frequency": "weekly"}).status_code == 200
    token = w.db.scalar(select(ReportSubscription.token))
    return w.client.post("/report-unsubscribe", json={"token": token})


def _cancel_download(w):
    url = f"{w.url}/report-downloads/{w.created('/saved-views', REPORT)}"
    assert w.client.put(url, json={"frequency": "weekly"}).status_code == 200
    return w.client.delete(url)


STOCK = {"data": {"options": '{"columns": {"product_ref": "C", "quantity": "Q"}}', "snapshot_date": "2026-03-01"},
         "files": {"file": ("existencias.csv", "C;Q\nA;1\n", "text/csv")}}


def _erase_customer(w):
    batch = w.batch(BatchStatus.CONFIRMED)
    batch.summary = {}
    w._make_line(batch, row=9, customer_ref="ANA")
    w.db.commit()
    return w.post("/customer-erasure", json={"customer": "ANA"})


def _delete_stock(w):
    response = w.post("/stock/snapshots", **STOCK)
    assert response.status_code == 201, response.text
    return w.client.delete(f"{w.url}/stock/snapshots/{response.json()['id']}")


class _Shop:
    def __init__(self, address, credentials):
        pass

    def check(self):
        pass


def _connect(w):
    get_settings().connections_key = SecretStr(Fernet.generate_key().decode())
    w.client.app.dependency_overrides[get_shop_clients] = lambda: {"woocommerce": _Shop}
    return w.post("/connections", json={"platform": "woocommerce", "address": "tienda.example.com", "key": "a",
                                        "secret": "b", "orders_since": "2026-01-01"})


def _upload_stock(w):
    assert w.post("/stock/snapshots", **STOCK).status_code == 201
    return w.post("/stock/upload", files=STOCK["files"])


def _merge(w):
    w.batch(BatchStatus.CONFIRMED)      # Con las ventas de los dos productos.
    return {"kind": "product", "code": "A-1", "main_code": "A-2"}


C = "/companies/{company_id}"
# (método, ruta): (lo que se apunta, cómo llamarla)
LOGGED = {
    ("POST", "/companies"): ("company.created", lambda w: w.client.post("/companies", json={"name": "Otra"})),
    ("POST", "/companies/example"): ("company.created", lambda w: w.client.post("/companies/example")),
    ("PATCH", C): ("company.updated", lambda w: w.client.patch(w.url, json={"name": "Cambiada"})),
    ("POST", C + "/deletion"): ("company.deletion_requested", lambda w: w.post("/deletion", json=DELETION)),
    ("DELETE", "/company-deletions/{company_id}"): ("company.deletion_cancelled", _cancel_deletion),
    ("PUT", C + "/benchmark"): ("company.benchmark_joined", lambda w: w.client.put(
        w.url + "/benchmark", json={"sector": "moda"})),
    ("PUT", C + "/targets"): ("company.targets_updated", lambda w: w.client.put(
        w.url + "/targets", json={"year": 2026, "currency": "EUR", "amounts": ["5"] * 12})),
    ("POST", C + "/invitations"): ("member.invited", lambda w: w.post(
        "/invitations", json={"email": "nueva@example.com", "role": "reader"})),
    ("DELETE", C + "/invitations/{invitation_id}"): ("member.invitation_revoked", lambda w:
        w.client.delete(f"{w.url}/invitations/{w.invitation().id}")),
    ("POST", "/invitations/register"): ("member.joined", _register),
    ("POST", "/invitations/accept"): ("member.joined", _accept),
    ("PATCH", C + "/members/{user_id}"): ("member.role_changed", lambda w: w.client.patch(
        f"{w.url}/members/{w.member().id}", json={"role": "reader"})),
    ("DELETE", C + "/members/{user_id}"): ("member.removed", lambda w: w.client.delete(
        f"{w.url}/members/{w.member().id}")),
    ("DELETE", C + "/membership"): ("member.left", _leave),
    ("POST", "/auth/account/delete"): ("member.account_deleted", _delete_account),
    ("POST", C + "/profiles"): ("profile.created", lambda w: w.post(
        "/profiles", json=TEMPLATE | {"name": "Nuevo"})),
    ("PUT", C + "/profiles/{profile_id}"): ("profile.updated", lambda w: w.client.put(
        f"{w.url}/profiles/{w.profile().id}", json=TEMPLATE | {"name": "Otro"})),
    ("DELETE", C + "/profiles/{profile_id}"): ("profile.deleted", lambda w: w.client.delete(
        f"{w.url}/profiles/{w.profile().id}")),
    ("POST", C + "/profiles/{profile_id}/archive"): ("profile.archived", lambda w: w.post(
        f"/profiles/{w.profile().id}/archive")),
    ("POST", C + "/profiles/{profile_id}/restore"): ("profile.restored", _restore),
    ("PUT", C + "/profiles/{profile_id}/auto-confirm"): ("profile.auto_confirm_on", lambda w: w.client.put(
        f"{w.url}/profiles/{w.profile().id}/auto-confirm", json={"enabled": True})),
    ("POST", C + "/imports"): ("import.uploaded", lambda w: w.post(
        "/imports", data={"profile_id": str(w.profile().id)},
        files={"file": ("ventas.csv", EXAMPLE_CSV, "text/csv")})),
    ("POST", C + "/imports/{batch_id}/confirm"): ("import.confirmed", lambda w: w.post(
        f"/imports/{w.batch(BatchStatus.PENDING_REVIEW).id}/confirm")),
    ("POST", C + "/imports/{batch_id}/discard"): ("import.discarded", lambda w: w.post(
        f"/imports/{w.batch(BatchStatus.PENDING_REVIEW).id}/discard")),
    ("POST", C + "/imports/{batch_id}/revert"): ("import.reverted", lambda w: w.post(
        f"/imports/{w.batch(BatchStatus.CONFIRMED).id}/revert")),
    ("POST", C + "/api-keys"): ("api_key.created", lambda w: w.post("/api-keys", json=_key(w))),
    ("DELETE", C + "/api-keys/{key_id}"): ("api_key.revoked", lambda w: w.client.delete(
        f"{w.url}/api-keys/{w.created('/api-keys', _key(w))}")),
    ("POST", C + "/connections"): ("connection.created", lambda w: _connect(w)),
    ("DELETE", C + "/connections/{connection_id}"): ("connection.removed", lambda w: w.client.delete(
        f"{w.url}/connections/{_connect(w).json()['id']}")),
    ("POST", C + "/connections/{connection_id}/fetch"): ("connection.refetched", lambda w: w.client.post(
        f"{w.url}/connections/{_connect(w).json()['id']}/fetch?everything=true")),
    ("POST", C + "/assistant-keys"): ("assistant_key.created", lambda w: w.post(
        "/assistant-keys", json={"name": "Claude"})),
    ("DELETE", C + "/assistant-keys/{key_id}"): ("assistant_key.revoked", lambda w: w.client.delete(
        f"{w.url}/assistant-keys/{w.created('/assistant-keys', {'name': 'Claude'})}")),
    ("PUT", C + "/report-subscription"): ("report.subscribed", lambda w: w.client.put(
        w.url + "/report-subscription", json={"frequency": "weekly"})),
    ("POST", "/report-unsubscribe"): ("report.unsubscribed", _unsubscribe),
    ("POST", C + "/saved-views"): ("view.shared", lambda w: w.post("/saved-views", json=VIEW)),
    ("PATCH", C + "/saved-views/{view_id}"): ("view.unshared", lambda w: w.client.patch(
        f"{w.url}/saved-views/{w.created('/saved-views', VIEW)}", json={"shared": False})),
    ("DELETE", C + "/saved-views/{view_id}"): ("view.deleted", lambda w: w.client.delete(
        f"{w.url}/saved-views/{w.created('/saved-views', VIEW)}")),
    ("PUT", C + "/report-downloads/{view_id}"): ("download.scheduled", lambda w: w.client.put(
        f"{w.url}/report-downloads/{w.created('/saved-views', REPORT)}", json={"frequency": "weekly"})),
    ("DELETE", C + "/report-downloads/{view_id}"): ("download.cancelled", _cancel_download),
    ("POST", C + "/stock/snapshots"): ("stock.uploaded", lambda w: w.post("/stock/snapshots", **STOCK)),
    ("POST", C + "/stock/upload"): ("stock.uploaded", _upload_stock),
    ("PUT", C + "/stock/orders/lead-time"): ("stock.lead_time", lambda w: w.client.put(
        w.url + "/stock/orders/lead-time", json={"supplier": "label:norte", "days": 5})),
    ("PUT", C + "/alert-subscription"): ("alert.subscribed", lambda w: w.client.put(
        w.url + "/alert-subscription", json={"subscribed": True})),
    ("POST", C + "/customer-erasure"): ("customer.erased", _erase_customer),
    ("DELETE", C + "/stock/snapshots/{snapshot_id}"): ("stock.deleted", _delete_stock),
    ("POST", C + "/notes"): ("note.created", lambda w: w.post("/notes", json=NOTE)),
    ("PUT", C + "/notes/{note_id}"): ("note.changed", lambda w: w.client.put(
        f"{w.url}/notes/{w.created('/notes', NOTE)}", json=NOTE | {"text": "Otra"})),
    ("DELETE", C + "/notes/{note_id}"): ("note.deleted", lambda w: w.client.delete(
        f"{w.url}/notes/{w.created('/notes', NOTE)}")),
    ("POST", C + "/merges"): ("merge.created", lambda w: w.post("/merges", json=_merge(w))),
    ("DELETE", C + "/merges/{merge_id}"): ("merge.undone", lambda w: w.client.delete(
        f"{w.url}/merges/{w.created('/merges', _merge(w))}")),
}


@pytest.fixture
def world(db, client, dev_user, make_company, make_user, join, make_batch, make_line, mailer):
    return World(db, client, dev_user, make_company, make_user, join, make_batch, make_line)


def test_every_route_that_writes_is_listed_here(client):
    routes = {(method.upper(), path)
              for path, operations in client.get("/openapi.json").json()["paths"].items()
              for method in operations if method != "get"}

    missing = routes - set(LOGGED) - set(NOT_LOGGED)
    assert not missing, ("Estas rutas escriben y no está dicho si quedan en el registro de actividad. "
                         "Añade cada una a LOGGED o a NOT_LOGGED (con su motivo) en "
                         f"tests/api/test_activity_routes.py: {sorted(missing)}")
    assert not set(LOGGED) & set(NOT_LOGGED), "una ruta está en las dos listas"
    gone = (set(LOGGED) | set(NOT_LOGGED)) - routes
    assert not gone, f"estas rutas ya no existen: quítalas de las listas: {sorted(gone)}"


def test_every_action_has_a_route_that_writes_it():
    assert {action for action, _ in LOGGED.values()} == {action.value for action in activity.Action} - {
        "view.changed", "company.benchmark_left", "profile.auto_confirm_off", "import.auto_confirmed", "alert.unsubscribed"}       # La de salir la mira test_benchmark.


@pytest.mark.parametrize("route", sorted(LOGGED), ids=lambda r: f"{r[0]} {r[1]}")
def test_the_route_leaves_an_entry(db, world, route):
    action, call = LOGGED[route]

    response = call(world)

    assert response.status_code < 300, response.text
    db.expire_all()
    entries = db.scalars(select(ActivityLog).where(ActivityLog.action == action)).all()
    assert entries, f"{route} no ha dejado «{action}» en el registro de actividad"
    for entry in entries:
        assert "contraseña" not in entry.target + entry.detail
        assert "enlace" not in entry.target + entry.detail       # El token de la invitación.
