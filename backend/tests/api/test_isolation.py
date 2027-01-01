"""Aislamiento entre empresas en toda la API (tarea 3.7, InsightFlow.md §5, D14).

Recorre todos los endpoints a partir del esquema OpenAPI:

1. Inventario: cada ruta de la API está clasificada aquí. Un endpoint nuevo hace
   fallar el test hasta que se añade, y con él sus comprobaciones de aislamiento.
2. Un usuario que no es miembro de la empresa B no puede leer ni cambiar nada de
   B, aunque conozca sus identificadores: 404, como si no existiera.
3. Un usuario miembro de A y de B no puede alcanzar un perfil o una carga de B a
   través de las rutas de A.
4. Los listados e indicadores de A no muestran nada de B.

Después de cada petición rechazada se comprueba que B sigue exactamente igual.
"""

import json
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import (ShopConnection, BatchStatus, Company, CompanyMembership, ImportBatch, ImportProfile,
                        Invitation, Role, SalesLine, User, StockItem, StockSnapshot)
from app.models import AssistantKey
from app.models.api_keys import ApiKey
from app.models.saved_views import SavedView, ViewScreen
from app.models.notes import ChartNote
from app.models.activity import ActivityLog
from app.models.alerts import Alert
from app.models.merges import CodeKind, DismissedMatch, MergedCode
from app.services.imports.profiles import load_builtin_profile

from .conftest import DEV_PASSWORD

pytestmark = pytest.mark.db

TEMPLATE = load_builtin_profile("tpv_tienda").model_dump(mode="json")
MARKER_AMOUNT = "777.7700"      # Importe que solo tiene la empresa B: no debe aparecer en A.
MARKER_CUSTOMER = "CLIENTE-DE-B"   # Cliente que solo tiene la empresa B.
MARKER_MEMBER = "miembro-de-b@example.com"   # Persona que solo es miembro de B.
MARKER_KEY = "clave-de-b"
MARKER_INVITED = "invitada-a-b@example.com"   # Persona invitada solo a B.
MARKER_VIEW = "vista-de-b"
MARKER_NOTE = "nota-de-b"
MARKER_STOCK = "existencias-de-b"
MARKER_MERGED = "CLIENTE-REPETIDO-DE-B"
PERIOD = {"date_from": "2026-03-01", "date_to": "2026-03-31"}
EXAMPLE_CSV = (Path(__file__).resolve().parents[2] / "sample-data" / "examples"
               / "tpv_tienda_cases.csv").read_bytes()


@dataclass
class World:
    a: Company
    b: Company
    b_profile: ImportProfile
    b_pending: ImportBatch       # Pendiente de revisar: se podría confirmar o descartar.
    b_confirmed: ImportBatch     # Confirmada: se podría revertir.
    b_member: User               # Solo es miembro de B: se le podría cambiar el rol o quitar.
    b_invitation: Invitation     # Invitación de B: se podría revocar.
    b_key: ApiKey                # Clave de subida de B: se podría revocar.
    b_view: SavedView            # Vista compartida de B: se podría cambiar o borrar.
    b_note: ChartNote
    b_stock: StockSnapshot       # Foto de existencias de B: se podría borrar.
    b_merge: MergedCode          # Un cliente de B unido a otro: se podría separar.
    storage: Path


B_CONNECTION = uuid.UUID(int=0xB)       # La tienda conectada de B: se podría desconectar (D141).


@pytest.fixture
def world(db, dev_user, make_company, make_user, join, make_batch, make_line, storage) -> World:
    a, b = make_company("Empresa A"), make_company("Empresa B")
    join(dev_user, a, Role.OWNER)
    b_member = make_user(MARKER_MEMBER)
    join(b_member, b, Role.OWNER)
    b_invitation = Invitation(company_id=b.id, email=MARKER_INVITED, role=Role.ADMIN,
                              token_hash="b" * 64,
                              expires_at=datetime.now(timezone.utc) + timedelta(days=7))
    db.add(b_invitation)
    profile = ImportProfile(company_id=b.id, name="Perfil de B", definition=TEMPLATE)
    db.add(profile)
    db.flush()
    b_key = ApiKey(company_id=b.id, name=MARKER_KEY, profile_id=profile.id, token_hash="c" * 64,
                   created_by=b_member.id)
    db.add(b_key)
    db.add(AssistantKey(company_id=b.id, name=MARKER_KEY, token_hash="d" * 64, created_by=b_member.id))
    b_view = SavedView(company_id=b.id, user_id=b_member.id, name=MARKER_VIEW, screen=ViewScreen.PANEL,
                       params={}, shared=True)
    db.add(b_view)
    b_note = ChartNote(company_id=b.id, author_id=b_member.id, date_from=date(2026, 3, 1),
                       date_to=date(2026, 3, 2), text=MARKER_NOTE)
    db.add(b_note)
    b_stock = StockSnapshot(company_id=b.id, snapshot_date=date(2026, 3, 15), filename=MARKER_STOCK,
                            currency="GBP", reading={})
    db.add(b_stock)
    db.flush()
    db.add(StockItem(snapshot_id=b_stock.id, company_id=b.id, store_key="none", product_ref=MARKER_STOCK,
                     quantity=Decimal(1)))
    db.add(ShopConnection(id=B_CONNECTION, company_id=b.id, platform="woocommerce", address="b.example.com",
                          credentials="x", orders_since=date(2026, 1, 1), created_by=b_member.id))
    b_merge = MergedCode(company_id=b.id, kind=CodeKind.CUSTOMER, code=MARKER_MERGED,
                         main_code=MARKER_CUSTOMER, joined_to=MARKER_CUSTOMER)
    db.add(b_merge)
    db.add(ActivityLog(company_id=b.id, user_id=b_member.id, action="profile.created",
                       target="Perfil de B"))
    db.add(Alert(company_id=b.id, kind="sales_drop", currency="EUR", period=date(2026, 3, 1),
                 data={"value": "777.77", "reference": "1000.00", "change_pct": "-22.2"}))
    db.flush()

    batches = {}
    for status in (BatchStatus.PENDING_REVIEW, BatchStatus.CONFIRMED):
        batch = make_batch(b, profile, content=status.value.encode())
        batch.status = status
        if status is BatchStatus.CONFIRMED:
            batch.confirmed_at = datetime.now(timezone.utc)
        make_line(batch, transaction_date=datetime(2026, 3, 10, 12, tzinfo=timezone.utc),
                  amount=Decimal(MARKER_AMOUNT), document_id="B-1", quantity=Decimal(1),
                  customer_ref=MARKER_CUSTOMER)
        original = storage / str(b.id) / str(batch.id) / "original.csv"
        original.parent.mkdir(parents=True)
        original.write_bytes(EXAMPLE_CSV)
        batches[status] = batch
    # Las peticiones comparten la sesión del test: un rechazo deshace lo no confirmado.
    db.commit()
    return World(a, b, profile, batches[BatchStatus.PENDING_REVIEW],
                 batches[BatchStatus.CONFIRMED], b_member, b_invitation, b_key, b_view, b_note, b_stock, b_merge, storage)


def state_of(db, world: World, company: Company) -> dict:
    """Todo lo que una petición podría cambiar de una empresa."""
    db.expire_all()
    stored = db.get(Company, company.id)
    return {
        "company": (stored.name, stored.timezone, stored.delete_after),
        "profiles": sorted((p.id, p.name, str(p.definition), str(p.archived_at)) for p in db.scalars(
            select(ImportProfile).where(ImportProfile.company_id == company.id))),
        "batches": sorted((b.id, b.status) for b in db.scalars(
            select(ImportBatch).where(ImportBatch.company_id == company.id))),
        "lines": db.scalar(select(func.count()).where(SalesLine.company_id == company.id)),
        "members": sorted((m.user_id, m.role) for m in db.scalars(
            select(CompanyMembership).where(CompanyMembership.company_id == company.id))),
        "invitations": sorted((i.id, i.email, i.role, i.token_hash) for i in db.scalars(
            select(Invitation).where(Invitation.company_id == company.id))),
        "api_keys": sorted((k.id, k.name, str(k.revoked_at)) for k in db.scalars(
            select(ApiKey).where(ApiKey.company_id == company.id))),
        "assistant_keys": sorted((k.id, k.name, str(k.revoked_at)) for k in db.scalars(
            select(AssistantKey).where(AssistantKey.company_id == company.id))),
        "saved_views": sorted((v.id, v.name, v.shared) for v in db.scalars(
            select(SavedView).where(SavedView.company_id == company.id))),
        "notes": sorted((n.id, n.text) for n in db.scalars(
            select(ChartNote).where(ChartNote.company_id == company.id))),
        "stock": sorted((s.id, s.filename) for s in db.scalars(
            select(StockSnapshot).where(StockSnapshot.company_id == company.id))),
        "connections": sorted((c.id, c.credentials, str(c.synced_until), str(c.next_run_at)) for c in db.scalars(
            select(ShopConnection).where(ShopConnection.company_id == company.id))),
        "merges": sorted((m.id, m.code, m.main_code) for m in db.scalars(
            select(MergedCode).where(MergedCode.company_id == company.id))),
        "dismissals": db.scalar(select(func.count()).where(DismissedMatch.company_id == company.id)),
        "files": sorted(str(p.relative_to(world.storage))
                        for p in (world.storage / str(company.id)).rglob("*") if p.is_file()),
    }


# --- Cómo llamar a cada ruta --------------------------------------------------
# Cada petición se construye con identificadores concretos: la empresa de la ruta
# y, si la ruta los usa, un perfil y una carga. Los cuerpos son válidos, para que
# un rechazo no pueda deberse a un error de validación.

def call(client, method, path, *, company, profile, batch, member, invitation, key_id=None,
         view_id=None, note_id=None, snapshot_id=None, merge_id=None):
    url = path.format(company_id=company.id, profile_id=profile.id, batch_id=batch.id,
                      user_id=member.id, invitation_id=invitation.id,
                      key_id=key_id, view_id=view_id, note_id=note_id, snapshot_id=snapshot_id, merge_id=merge_id,
                      connection_id=B_CONNECTION)
    if "/stock/" in path and method == "POST":
        data = {"options": json.dumps({"columns": {"product_ref": "Código", "quantity": "Cantidad"}}),
                "snapshot_date": "2026-03-15"}
        return client.post(url, data=data, files={"file": ("e.csv", "Código;Cantidad\nA;1\n", "text/csv")})
    if path.endswith("/stock/product"):
        return client.get(url, params={"product_ref": MARKER_STOCK})
    if path.endswith("/orders/lead-time"):
        return client.put(url, json={"supplier": "label:x", "days": 3})
    if "/stock" in path:
        return client.request(method, url)
    if path.endswith("/merges") and method == "POST":
        return client.post(url, json={"kind": "customer", "code": MARKER_CUSTOMER, "main_code": "OTRO"})
    if path.endswith("/dismissals"):
        return client.post(url, json={"kind": "customer", "code": MARKER_CUSTOMER, "other_code": "OTRO"})
    if "/merges" in path and method == "GET":
        code = {"code": MARKER_MERGED} if path.endswith("/group") else {}
        return client.get(url, params={"kind": "customer"} | code)
    if "/notes" in path and method in ("POST", "PUT"):
        return client.request(method, url, json={"date_from": "2026-03-01", "date_to": "2026-03-01",
                                                 "text": "Nueva"})
    if path.endswith("/alerts/read"):
        return client.post(url, json={"ids": []})
    if path.endswith("/saved-views") and method == "POST":
        return client.post(url, json={"name": "Nueva", "screen": "panel"})
    if path.endswith("/saved-views/{view_id}") and method == "PATCH":
        return client.patch(url, json={"name": "Cambiada"})
    if (method, path) == ("POST", "/companies/{company_id}/api-keys"):
        return client.post(url, json={"name": "Nueva", "profile_id": str(profile.id)})
    if (method, path) == ("POST", "/companies/{company_id}/connections"):
        return client.post(url, json={"platform": "woocommerce", "address": "tienda.invalid", "key": "a",
                                      "secret": "b", "orders_since": "2026-01-01"})
    if path.endswith("/customer-names"):
        return client.post(url, json={"customers": [MARKER_CUSTOMER]})
    if (method, path) == ("POST", "/companies/{company_id}/assistant-keys"):
        return client.post(url, json={"name": "Nueva"})
    if (method, path) == ("POST", "/companies/{company_id}/invitations"):
        return client.post(url, json={"email": "nueva@example.com", "role": "owner"})
    if (method, path) == ("PATCH", "/companies/{company_id}/members/{user_id}"):
        return client.patch(url, json={"role": "reader"})
    if (method, path) == ("POST", "/companies/{company_id}/imports"):
        return client.post(url, data={"profile_id": str(profile.id)},
                           files={"file": ("ventas.csv", EXAMPLE_CSV, "text/csv")})
    if (method, path) == ("POST", "/companies/{company_id}/imports/inspect"):
        return client.post(url, files={"file": ("ventas.csv", EXAMPLE_CSV, "text/csv")})
    if (method, path) == ("POST", "/companies/{company_id}/imports/overview"):
        return client.post(url, data={"profile_id": str(profile.id)},
                           files={"file": ("ventas.csv", EXAMPLE_CSV, "text/csv")})
    if (method, path) == ("POST", "/companies/{company_id}/imports/preview"):
        return client.post(url, data={"profile": json.dumps(TEMPLATE)},
                           files={"file": ("ventas.csv", EXAMPLE_CSV, "text/csv")})
    if path.endswith("/auto-confirm"):
        return client.put(url, json={"enabled": True})
    if path.endswith("/deletion"):
        return client.post(url, json={"password": DEV_PASSWORD, "name": company.name})
    if "/report-downloads/" in path and method == "PUT":
        return client.put(url, json={"frequency": "weekly"})
    if "/report-downloads/" in path:
        return client.delete(url)
    if path.endswith("/alert-subscription") and method == "PUT":
        return client.put(url, json={"subscribed": True})
    if path.endswith("/customer-erasure"):
        return client.post(url, json={"customer": MARKER_CUSTOMER})
    if path.endswith("/report-subscription") and method == "PUT":
        return client.put(url, json={"frequency": "weekly"})
    if path.endswith("/benchmark") and method == "PUT":
        return client.put(url, json={"sector": "moda"})
    if path.endswith("/targets") and method == "PUT":
        return client.put(url, json={"year": 2026, "currency": "GBP", "amounts": ["5"] * 12})
    if path.endswith("/targets"):
        return client.get(url, params={"year": 2026})
    if method == "PATCH":
        return client.patch(url, json={"name": "Cambiada", "timezone": "Europe/London"})
    if method in ("POST", "PUT") and path.endswith("/profiles") or method == "PUT":
        return client.request(method, url, json=TEMPLATE | {"name": "Perfil nuevo"})
    if path.endswith("/reconciliation"):
        return client.get(url, params=PERIOD | {"currency": "GBP", "total": "0"})
    if path.endswith("/indicators/evolution"):
        return client.get(url, params=PERIOD | {"granularity": "day"})
    if path.endswith("/products/evolution"):
        return client.get(url, params=PERIOD | {"currency": "GBP", "product_ref": "85123A",
                                                "granularity": "day"})
    if "/customers/" in path and "/rfm" not in path and "/segments" not in path:
        # Un cliente de B: su ficha no debe existir para A.
        return client.get(url, params=PERIOD | {"currency": "GBP", "customer": MARKER_CUSTOMER})
    if path.endswith("/reports/run") or path.endswith("/reports/export"):
        # Por cliente, producto y tienda: lo de B se vería en las filas.
        return client.get(url, params=PERIOD | {"group": ["customer", "store"], "figure": "net_sales"})
    if path.endswith("/origins/export"):
        return client.get(url, params=PERIOD | {"currency": "GBP", "dimension": "store"})
    if path.endswith("/export"):
        return client.get(url, params=PERIOD | {"currency": "GBP"})     # La moneda de B.
    if path.endswith("/products/stopping"):
        return client.get(url, params={"currency": "GBP"})
    if path.endswith("/products/together"):
        return client.get(url, params=PERIOD | {"currency": "GBP", "product": "85123A"})
    if path.endswith("/products/groups"):
        return client.get(url, params=PERIOD | {"currency": "GBP"})
    if path.endswith("/products"):
        return client.get(url, params=PERIOD | {"currency": "GBP"})
    if path.endswith("/search"):
        return client.get(url, params={"q": MARKER_CUSTOMER[:7]})     # Un cliente de B.
    if path.endswith("/orders"):
        return client.get(url, params={"number": "B-1"})             # Un pedido de B.
    if path.endswith("/products/summary"):
        return client.get(url, params=PERIOD)
    if path.endswith("/new-customers/evolution"):
        return client.get(url, params=PERIOD | {"currency": "GBP", "granularity": "day"})
    if "/returns" in path:
        return client.get(url, params=PERIOD | {"currency": "GBP"})
    if path.endswith("/sales-times") or path.endswith("/taxes"):
        return client.get(url, params=PERIOD)
    if path.endswith("/cohorts") or path.endswith("/cohorts/spend"):
        return client.get(url, params={"currency": "GBP"})
    if path.endswith("/new-customers"):
        return client.get(url, params=PERIOD)
    if path.endswith("/cohorts/second-purchase"):
        return client.get(url, params=PERIOD | {"currency": "GBP"})
    if path.endswith("/countries/evolution"):
        return client.get(url, params=PERIOD | {"currency": "GBP", "country": "GB",
                                                "granularity": "day"})
    if path.endswith("/products/comparison"):
        return client.get(url, params=PERIOD | {"currency": "GBP", "product_ref": ["85123A"]})
    if path.endswith("/categories/comparison"):
        return client.get(url, params=PERIOD | {"currency": "GBP", "category": ["none"]})
    if path.endswith(("/models/detail", "/models/together")):
        return client.get(url, params=PERIOD | {"currency": "GBP", "model": "label:x"})
    if path.endswith("/regions/evolution"):
        return client.get(url, params=PERIOD | {"currency": "GBP", "country": "GB",
                                                "region": "none"})
    if path.endswith("/origins"):
        return client.get(url, params=PERIOD | {"dimension": "store"})
    if path.endswith(("/indicators", "/indicators/why", "/rfm", "/countries", "/regions", "/categories", "/models", "/returns/promotions",
                      "/today/movers", "/today/pace")):
        return client.get(url, params=PERIOD)
    if path.endswith(("/rfm/customers", "/rfm/distribution")) or "/segments" in path:
        return client.get(url, params=PERIOD | {"currency": "GBP"})     # La moneda de B.
    return client.request(method, url)


# Rutas que no dependen de una empresa. /companies (GET) se prueba aparte.
GLOBAL_ROUTES = {
    ("GET", "/health"),
    ("POST", "/mcp"),        # D109: la empresa la dice la clave (test_assistant.py).
    ("GET", "/companies"),
    ("GET", "/companies/overview"),     # D110: se prueba en test_company_overview.py.
    ("POST", "/companies"),
    ("POST", "/companies/example"),
    ("GET", "/profile-templates"),
    ("POST", "/auth/login"),
    ("POST", "/auth/logout"),
    ("POST", "/auth/login/code"),
    ("GET", "/auth/signup"),
    ("POST", "/auth/signup"),
    ("POST", "/auth/signup/confirm"),
    ("POST", "/auth/two-factor/setup"),
    ("POST", "/auth/two-factor/enable"),
    ("POST", "/auth/two-factor/disable"),
    ("POST", "/invitations/info"),
    ("POST", "/report-unsubscribe/info"),
    ("POST", "/report-unsubscribe"),
    ("POST", "/invitations/register"),
    ("POST", "/invitations/accept"),
    ("GET", "/auth/me"),
    ("PUT", "/auth/language"),
    ("POST", "/auth/password"),
    ("POST", "/auth/password/forgot"),
    ("POST", "/auth/password/reset"),
    ("POST", "/auth/account/delete"),
    ("GET", "/company-deletions"),
    # Solo empresas de las que el usuario es propietario (tests/api/test_deletion.py).
    ("DELETE", "/company-deletions/{company_id}"),
}

# Las únicas que responden sin sesión (D33); /auth/logout, sin sesión, no hace nada.
# Aceptar una invitación es antes de tener sesión: la protege el enlace (D44).
PUBLIC_ROUTES = {("POST", "/mcp"),       # La protege su propia clave (D109).
                 ("GET", "/health"), ("POST", "/auth/login"), ("POST", "/auth/logout"),
                 # Crear una cuenta es antes de tener sesión (D94).
                 ("GET", "/auth/signup"), ("POST", "/auth/signup"), ("POST", "/auth/signup/confirm"),
                 # El segundo paso del login: lo protege el resguardo del primero (D95).
                 ("POST", "/auth/login/code"),
                 ("POST", "/invitations/info"), ("POST", "/invitations/register"),
                 ("POST", "/invitations/accept"),
                 # Dejar de recibir el informe (D90): lo protege el token del correo.
                 ("POST", "/report-unsubscribe/info"), ("POST", "/report-unsubscribe"),
                 # Quien ha olvidado la contraseña no puede tener sesión (D60).
                 ("POST", "/auth/password/forgot"), ("POST", "/auth/password/reset")}

# Rutas de una empresa, con la carga sobre la que actúan si usan {batch_id}:
# la que permitiría la operación si la empresa fuera la correcta.
COMPANY_ROUTES = {
    ("GET", "/companies/{company_id}"): None,
    ("PATCH", "/companies/{company_id}"): None,
    ("GET", "/companies/{company_id}/alerts"): None,
    ("POST", "/companies/{company_id}/alerts/read"): None,
    ("POST", "/companies/{company_id}/deletion"): None,
    ("DELETE", "/companies/{company_id}/example"): None,
    ("GET", "/companies/{company_id}/profiles"): None,
    ("POST", "/companies/{company_id}/profiles"): None,
    ("GET", "/companies/{company_id}/profiles/{profile_id}"): None,
    ("PUT", "/companies/{company_id}/profiles/{profile_id}"): None,
    ("DELETE", "/companies/{company_id}/profiles/{profile_id}"): None,
    ("POST", "/companies/{company_id}/profiles/{profile_id}/archive"): None,
    ("POST", "/companies/{company_id}/profiles/{profile_id}/restore"): None,
    ("PUT", "/companies/{company_id}/profiles/{profile_id}/auto-confirm"): None,
    ("GET", "/companies/{company_id}/imports"): None,
    ("POST", "/companies/{company_id}/imports"): None,
    ("POST", "/companies/{company_id}/imports/inspect"): None,
    ("POST", "/companies/{company_id}/imports/overview"): None,
    ("POST", "/companies/{company_id}/imports/preview"): None,
    ("GET", "/companies/{company_id}/imports/{batch_id}"): "confirmed",
    ("GET", "/companies/{company_id}/imports/{batch_id}/issues"): "confirmed",
    ("GET", "/companies/{company_id}/imports/{batch_id}/overlaps"): "confirmed",
    ("POST", "/companies/{company_id}/imports/{batch_id}/confirm"): "pending",
    ("POST", "/companies/{company_id}/imports/{batch_id}/discard"): "pending",
    ("POST", "/companies/{company_id}/imports/{batch_id}/revert"): "confirmed",
    ("GET", "/companies/{company_id}/indicators"): None,
    ("GET", "/companies/{company_id}/indicators/evolution"): None,
    ("GET", "/companies/{company_id}/indicators/coverage"): None,
    ("GET", "/companies/{company_id}/indicators/why"): None,
    ("GET", "/companies/{company_id}/indicators/forecast"): None,
    ("GET", "/companies/{company_id}/today/movers"): None,
    ("GET", "/companies/{company_id}/today/pace"): None,
    ("GET", "/companies/{company_id}/today/attention"): None,
    ("GET", "/companies/{company_id}/benchmark"): None,
    ("PUT", "/companies/{company_id}/benchmark"): {"sector": "moda"},
    ("GET", "/companies/{company_id}/rfm"): None,
    ("GET", "/companies/{company_id}/rfm/customers"): None,
    ("GET", "/companies/{company_id}/rfm/distribution"): None,
    ("GET", "/companies/{company_id}/segments"): None,
    ("GET", "/companies/{company_id}/segments/customers"): None,
    ("GET", "/companies/{company_id}/countries"): None,
    ("GET", "/companies/{company_id}/countries/evolution"): None,
    ("GET", "/companies/{company_id}/products"): None,
    ("GET", "/companies/{company_id}/products/summary"): None,
    ("GET", "/companies/{company_id}/products/evolution"): None,
    ("GET", "/companies/{company_id}/products/comparison"): None,
    ("GET", "/companies/{company_id}/products/together"): None,
    ("GET", "/companies/{company_id}/products/stopping"): None,
    ("GET", "/companies/{company_id}/products/groups"): None,
    ("GET", "/companies/{company_id}/categories"): None,
    ("GET", "/companies/{company_id}/models"): None,
    ("GET", "/companies/{company_id}/categories/comparison"): None,
    ("GET", "/companies/{company_id}/models/detail"): None,
    ("GET", "/companies/{company_id}/models/together"): None,
    ("GET", "/companies/{company_id}/regions"): None,
    ("GET", "/companies/{company_id}/origins"): None,
    ("GET", "/companies/{company_id}/origins/values"): None,
    ("GET", "/companies/{company_id}/regions/evolution"): None,
    ("GET", "/companies/{company_id}/origins/export"): None,
    ("GET", "/companies/{company_id}/products/export"): None,
    ("GET", "/companies/{company_id}/categories/export"): None,
    ("GET", "/companies/{company_id}/models/export"): None,
    ("GET", "/companies/{company_id}/countries/export"): None,
    ("GET", "/companies/{company_id}/regions/export"): None,
    ("GET", "/companies/{company_id}/segments/customers/export"): None,
    ("GET", "/companies/{company_id}/customers/detail"): None,
    ("GET", "/companies/{company_id}/customers/rhythm"): None,
    ("GET", "/companies/{company_id}/customers/documents"): None,
    ("GET", "/companies/{company_id}/customers/products"): None,
    ("GET", "/companies/{company_id}/customers/segment"): None,
    ("GET", "/companies/{company_id}/customers/lapsing"): None,
    ("GET", "/companies/{company_id}/customers/declining"): None,
    ("GET", "/companies/{company_id}/customers/dropped-products"): None,
    ("GET", "/companies/{company_id}/taxes"): None,
    ("GET", "/companies/{company_id}/taxes/export"): None,
    ("GET", "/companies/{company_id}/segments/contacts"): None,
    ("GET", "/companies/{company_id}/segments/contacts/export"): None,
    ("GET", "/companies/{company_id}/customers/lapsing/contacts"): None,
    ("GET", "/companies/{company_id}/customers/lapsing/contacts/export"): None,
    ("GET", "/companies/{company_id}/returns"): None,
    ("GET", "/companies/{company_id}/returns/evolution"): None,
    ("GET", "/companies/{company_id}/returns/products"): None,
    ("GET", "/companies/{company_id}/returns/categories"): None,
    ("GET", "/companies/{company_id}/returns/promotions"): None,
    ("GET", "/companies/{company_id}/new-customers"): None,
    ("GET", "/companies/{company_id}/targets"): None,
    ("GET", "/companies/{company_id}/report-subscription"): None,
    ("PUT", "/companies/{company_id}/report-subscription"): None,
    ("PUT", "/companies/{company_id}/targets"): None,
    ("GET", "/companies/{company_id}/targets/progress"): None,
    ("GET", "/companies/{company_id}/cohorts"): None,
    ("GET", "/companies/{company_id}/cohorts/spend"): None,
    ("GET", "/companies/{company_id}/cohorts/second-purchase"): None,
    ("GET", "/companies/{company_id}/sales-times"): None,
    ("GET", "/companies/{company_id}/search"): None,
    ("GET", "/companies/{company_id}/orders"): None,
    ("GET", "/companies/{company_id}/new-customers/evolution"): None,
    ("GET", "/companies/{company_id}/members"): None,
    ("PATCH", "/companies/{company_id}/members/{user_id}"): None,
    ("DELETE", "/companies/{company_id}/members/{user_id}"): None,
    ("DELETE", "/companies/{company_id}/membership"): None,
    ("GET", "/companies/{company_id}/invitations"): None,
    ("POST", "/companies/{company_id}/invitations"): None,
    ("DELETE", "/companies/{company_id}/invitations/{invitation_id}"): None,
    ("GET", "/companies/{company_id}/api-keys"): None,
    ("GET", "/companies/{company_id}/data-download"): None,
    ("GET", "/companies/{company_id}/reconciliation"): None,
    ("POST", "/companies/{company_id}/api-keys"): None,
    ("DELETE", "/companies/{company_id}/api-keys/{key_id}"): None,
    ("GET", "/companies/{company_id}/assistant-keys"): None,
    ("GET", "/companies/{company_id}/connections"): None,
    ("POST", "/companies/{company_id}/connections"): None,
    ("POST", "/companies/{company_id}/connections/{connection_id}/fetch"): None,
    ("DELETE", "/companies/{company_id}/connections/{connection_id}"): None,
    ("POST", "/companies/{company_id}/customer-names"): None,
    ("POST", "/companies/{company_id}/assistant-keys"): None,
    ("DELETE", "/companies/{company_id}/assistant-keys/{key_id}"): None,
    ("GET", "/companies/{company_id}/saved-views"): None,
    ("GET", "/companies/{company_id}/reports/catalog"): None,
    ("GET", "/companies/{company_id}/report-downloads"): None,
    ("PUT", "/companies/{company_id}/report-downloads/{view_id}"): None,
    ("DELETE", "/companies/{company_id}/report-downloads/{view_id}"): None,
    ("GET", "/companies/{company_id}/reports/run"): None,
    ("GET", "/companies/{company_id}/reports/export"): None,
    ("POST", "/companies/{company_id}/saved-views"): None,
    ("PATCH", "/companies/{company_id}/saved-views/{view_id}"): None,
    ("DELETE", "/companies/{company_id}/saved-views/{view_id}"): None,
    ("GET", "/companies/{company_id}/notes"): None,
    ("GET", "/companies/{company_id}/activity"): None,
    ("POST", "/companies/{company_id}/notes"): None,
    ("PUT", "/companies/{company_id}/notes/{note_id}"): None,
    ("DELETE", "/companies/{company_id}/notes/{note_id}"): None,
    ("POST", "/companies/{company_id}/stock/inspect"): None,
    ("POST", "/companies/{company_id}/stock/preview"): None,
    ("GET", "/companies/{company_id}/stock/snapshots"): None,
    ("POST", "/companies/{company_id}/stock/snapshots"): None,
    ("DELETE", "/companies/{company_id}/stock/snapshots/{snapshot_id}"): None,
    ("POST", "/companies/{company_id}/stock/upload"): None,
    ("GET", "/companies/{company_id}/stock/orders"): None,
    ("PUT", "/companies/{company_id}/stock/orders/lead-time"): None,
    ("GET", "/companies/{company_id}/stock/orders/export"): None,
    ("GET", "/companies/{company_id}/alert-subscription"): None,
    ("PUT", "/companies/{company_id}/alert-subscription"): None,
    ("POST", "/companies/{company_id}/customer-erasure"): None,
    ("GET", "/companies/{company_id}/stock"): None,
    ("GET", "/companies/{company_id}/stock/product"): None,
    ("GET", "/companies/{company_id}/stock/export"): None,
    ("GET", "/companies/{company_id}/merges"): None,
    ("POST", "/companies/{company_id}/merges"): None,
    ("DELETE", "/companies/{company_id}/merges/{merge_id}"): None,
    ("GET", "/companies/{company_id}/merges/group"): None,
    ("GET", "/companies/{company_id}/merges/suggestions"): None,
    ("POST", "/companies/{company_id}/merges/dismissals"): None,
}

# Rutas que apuntan a algo de la empresa además de a la empresa: un perfil o una carga.
NESTED_ROUTES = {route for route in COMPANY_ROUTES
                 if "{profile_id}" in route[1] or "{batch_id}" in route[1]
                 or "{user_id}" in route[1] or "{invitation_id}" in route[1]
                 or "{key_id}" in route[1] or "{view_id}" in route[1]
                 or "{note_id}" in route[1] or "{snapshot_id}" in route[1]
                 or "{merge_id}" in route[1] or "{connection_id}" in route[1]
                 or route in {("POST", "/companies/{company_id}/merges"),
                              ("POST", "/companies/{company_id}/merges/dismissals"),
                              ("POST", "/companies/{company_id}/imports"),
                              ("GET", "/companies/{company_id}/customers/detail"),
                              ("GET", "/companies/{company_id}/customers/rhythm"),
                              ("GET", "/companies/{company_id}/orders"),
                              ("POST", "/companies/{company_id}/api-keys")}}

# Listados y agregados de una empresa.
LISTING_ROUTES = {
    ("GET", "/companies/{company_id}/profiles"),
    ("GET", "/companies/{company_id}/imports"),
    # Dice qué perfiles de la empresa encajan con el archivo: no debe nombrar los de B.
    ("POST", "/companies/{company_id}/imports/inspect"),
    ("GET", "/companies/{company_id}/indicators"),
    ("GET", "/companies/{company_id}/indicators/evolution"),
    ("GET", "/companies/{company_id}/indicators/coverage"),
    ("GET", "/companies/{company_id}/indicators/why"),
    ("GET", "/companies/{company_id}/today/movers"),
    ("GET", "/companies/{company_id}/today/pace"),
    ("GET", "/companies/{company_id}/today/attention"),
    ("GET", "/companies/{company_id}/rfm"),
    ("GET", "/companies/{company_id}/rfm/customers"),
    ("GET", "/companies/{company_id}/rfm/distribution"),
    ("GET", "/companies/{company_id}/segments"),
    ("GET", "/companies/{company_id}/segments/customers"),
    ("GET", "/companies/{company_id}/countries"),
    ("GET", "/companies/{company_id}/countries/evolution"),
    ("GET", "/companies/{company_id}/products"),
    ("GET", "/companies/{company_id}/products/summary"),
    ("GET", "/companies/{company_id}/products/evolution"),
    ("GET", "/companies/{company_id}/products/comparison"),
    ("GET", "/companies/{company_id}/products/together"),
    ("GET", "/companies/{company_id}/products/stopping"),
    ("GET", "/companies/{company_id}/products/groups"),
    ("GET", "/companies/{company_id}/categories"),
    ("GET", "/companies/{company_id}/models"),
    ("GET", "/companies/{company_id}/categories/comparison"),
    ("GET", "/companies/{company_id}/models/detail"),
    ("GET", "/companies/{company_id}/models/together"),
    ("GET", "/companies/{company_id}/regions"),
    ("GET", "/companies/{company_id}/origins"),
    ("GET", "/companies/{company_id}/origins/values"),
    ("GET", "/companies/{company_id}/regions/evolution"),
    ("GET", "/companies/{company_id}/origins/export"),
    ("GET", "/companies/{company_id}/products/export"),
    ("GET", "/companies/{company_id}/categories/export"),
    ("GET", "/companies/{company_id}/models/export"),
    ("GET", "/companies/{company_id}/countries/export"),
    ("GET", "/companies/{company_id}/regions/export"),
    ("GET", "/companies/{company_id}/segments/customers/export"),
    ("GET", "/companies/{company_id}/customers/documents"),
    ("GET", "/companies/{company_id}/customers/products"),
    ("GET", "/companies/{company_id}/customers/segment"),
    ("GET", "/companies/{company_id}/customers/lapsing"),
    ("GET", "/companies/{company_id}/customers/declining"),
    ("GET", "/companies/{company_id}/customers/dropped-products"),
    ("GET", "/companies/{company_id}/taxes"),
    ("GET", "/companies/{company_id}/taxes/export"),
    ("GET", "/companies/{company_id}/segments/contacts"),
    ("GET", "/companies/{company_id}/segments/contacts/export"),
    ("GET", "/companies/{company_id}/customers/lapsing/contacts"),
    ("GET", "/companies/{company_id}/customers/lapsing/contacts/export"),
    ("GET", "/companies/{company_id}/returns"),
    ("GET", "/companies/{company_id}/returns/evolution"),
    ("GET", "/companies/{company_id}/returns/products"),
    ("GET", "/companies/{company_id}/returns/categories"),
    ("GET", "/companies/{company_id}/returns/promotions"),
    ("GET", "/companies/{company_id}/new-customers"),
    ("GET", "/companies/{company_id}/cohorts"),
    ("GET", "/companies/{company_id}/cohorts/spend"),
    ("GET", "/companies/{company_id}/cohorts/second-purchase"),
    ("GET", "/companies/{company_id}/sales-times"),
    ("GET", "/companies/{company_id}/new-customers/evolution"),
    ("GET", "/companies/{company_id}/search"),
    ("GET", "/companies/{company_id}/members"),
    ("GET", "/companies/{company_id}/invitations"),
    ("GET", "/companies/{company_id}/api-keys"),
    ("GET", "/companies/{company_id}/assistant-keys"),
    ("GET", "/companies/{company_id}/connections"),
    ("POST", "/companies/{company_id}/customer-names"),
    ("GET", "/companies/{company_id}/reconciliation"),
    ("GET", "/companies/{company_id}/saved-views"),
    ("GET", "/companies/{company_id}/reports/catalog"),
    ("GET", "/companies/{company_id}/reports/run"),
    ("GET", "/companies/{company_id}/reports/export"),
    ("GET", "/companies/{company_id}/report-downloads"),
    ("GET", "/companies/{company_id}/notes"),
    ("GET", "/companies/{company_id}/activity"),
    ("GET", "/companies/{company_id}/alerts"),
    ("GET", "/companies/{company_id}/stock"),
    ("GET", "/companies/{company_id}/stock/snapshots"),
    ("GET", "/companies/{company_id}/stock/product"),
    ("GET", "/companies/{company_id}/stock/export"),
    ("GET", "/companies/{company_id}/stock/orders"),
    ("GET", "/companies/{company_id}/stock/orders/export"),
    ("GET", "/companies/{company_id}/merges"),
    ("GET", "/companies/{company_id}/merges/suggestions"),
}


def batch_for(world: World, route) -> ImportBatch:
    return world.b_pending if COMPANY_ROUTES[route] == "pending" else world.b_confirmed


def ids(route) -> str:
    return f"{route[0]} {route[1]}"


# --- 1. Inventario -------------------------------------------------------------

def test_every_route_of_the_api_is_checked_here(client):
    routes = {(method.upper(), path)
              for path, operations in client.get("/openapi.json").json()["paths"].items()
              for method in operations}

    unclassified = routes - GLOBAL_ROUTES - set(COMPANY_ROUTES)
    assert not unclassified, ("Rutas nuevas sin comprobar el aislamiento entre empresas; "
                              f"añádelas a este archivo: {sorted(unclassified)}")
    assert routes >= GLOBAL_ROUTES | set(COMPANY_ROUTES), "una ruta de este archivo ya no existe"


# --- 2. Sin sesión ---------------------------------------------------------------

@pytest.mark.parametrize("route", sorted((GLOBAL_ROUTES - PUBLIC_ROUTES) | set(COMPANY_ROUTES)), ids=ids)
def test_without_a_session_nothing_is_reachable(client, db, world, route):
    before = state_of(db, world, world.b)
    client.cookies.clear()

    if route in COMPANY_ROUTES:
        response = call(client, *route, company=world.b, profile=world.b_profile,
                        batch=batch_for(world, route), member=world.b_member,
                        invitation=world.b_invitation, key_id=world.b_key.id, view_id=world.b_view.id, note_id=world.b_note.id, snapshot_id=world.b_stock.id,
                        merge_id=world.b_merge.id)
    else:
        response = client.request(route[0], route[1].format(company_id=world.b.id),
                                  json={"name": "Nueva"})

    assert response.status_code == 401, response.text
    assert response.json() == {"detail": "Inicia sesión para continuar."}
    assert state_of(db, world, world.b) == before


# --- 3. Un usuario ajeno a la empresa -------------------------------------------

@pytest.mark.parametrize("route", sorted(COMPANY_ROUTES), ids=ids)
def test_an_outsider_cannot_reach_anything_of_a_company(client, db, world, route):
    before = state_of(db, world, world.b)

    response = call(client, *route, company=world.b, profile=world.b_profile,
                    batch=batch_for(world, route), member=world.b_member,
                        invitation=world.b_invitation, key_id=world.b_key.id, view_id=world.b_view.id, note_id=world.b_note.id, snapshot_id=world.b_stock.id,
                        merge_id=world.b_merge.id)

    assert response.status_code == 404, response.text
    assert response.json() == {"detail": "Empresa no encontrada"}
    assert state_of(db, world, world.b) == before


def test_the_company_list_does_not_show_companies_of_others(client, world):
    assert [c["id"] for c in client.get("/companies").json()] == [str(world.a.id)]


# --- 4. Miembro de las dos: lo de B no se alcanza por las rutas de A -------------

@pytest.mark.parametrize("route", sorted(NESTED_ROUTES), ids=ids)
def test_a_member_of_both_cannot_reach_b_through_a(client, db, dev_user, join, world, route):
    join(dev_user, world.b, Role.OWNER)     # Propietario de las dos: el permiso no es el motivo.
    db.commit()
    before_a, before_b = state_of(db, world, world.a), state_of(db, world, world.b)

    response = call(client, *route, company=world.a, profile=world.b_profile,
                    batch=batch_for(world, route), member=world.b_member,
                        invitation=world.b_invitation, key_id=world.b_key.id, view_id=world.b_view.id, note_id=world.b_note.id, snapshot_id=world.b_stock.id,
                        merge_id=world.b_merge.id)

    assert response.status_code == 404, response.text
    assert state_of(db, world, world.b) == before_b
    assert state_of(db, world, world.a) == before_a


# --- 5. Los listados de A no muestran nada de B ----------------------------------

@pytest.mark.parametrize("route", sorted(LISTING_ROUTES), ids=ids)
def test_listings_of_a_show_nothing_of_b(client, db, dev_user, join, world, route):
    join(dev_user, world.b, Role.OWNER)
    db.commit()

    response = call(client, *route, company=world.a, profile=world.b_profile,
                    batch=world.b_confirmed, member=world.b_member,
                        invitation=world.b_invitation, key_id=world.b_key.id, view_id=world.b_view.id, note_id=world.b_note.id, snapshot_id=world.b_stock.id,
                        merge_id=world.b_merge.id)

    assert response.status_code == 200, response.text
    for secret in (world.b_profile.id, world.b_pending.id, world.b_confirmed.id,
                   "Perfil de B", "777.77", MARKER_CUSTOMER, MARKER_MEMBER,
                   world.b_member.id, MARKER_INVITED, world.b_invitation.id, MARKER_KEY, world.b_key.id,
                   MARKER_VIEW, world.b_view.id, MARKER_NOTE, world.b_note.id, world.b_stock.id,
                   B_CONNECTION, "b.example.com"):
        assert str(secret) not in response.text
    if not route[1].endswith("/stock/product"):
        assert MARKER_STOCK not in response.text


# --- Segunda barrera: la base de datos (tarea E11) -----------------------------

def _forgetful_get_batch(session, *, access, batch_id):
    """get_batch con un fallo a propósito: no filtra por la empresa del acceso."""
    from app.services.imports.persistence import BatchNotFound

    batch = session.get(ImportBatch, batch_id, populate_existing=True)
    if batch is None:
        raise BatchNotFound(f"no existe la carga {batch_id} en esta empresa")
    return batch


def _forgetful_list_batches(session, *, access, limit=50, after=None):
    from app.services.pagination import Page

    return Page(items=list(session.scalars(select(ImportBatch))), next_cursor=None)


def test_a_forgotten_company_filter_is_stopped_by_the_database(client, db, world, monkeypatch):
    monkeypatch.setattr("app.services.imports.persistence.get_batch", _forgetful_get_batch)
    monkeypatch.setattr("app.services.imports.persistence.list_batches", _forgetful_list_batches)

    # Con la consulta sin filtro, solo la seguridad a nivel de fila separa las empresas.
    one = client.get(f"/companies/{world.a.id}/imports/{world.b_confirmed.id}")
    listed = client.get(f"/companies/{world.a.id}/imports").json()

    assert one.status_code == 404
    assert listed["items"] == []


def test_without_row_level_security_the_forgotten_filter_would_leak(client, db, world, monkeypatch):
    """Control del test anterior: sin entrar en la empresa, el fallo sí filtraría datos."""
    monkeypatch.setattr("app.services.imports.persistence.get_batch", _forgetful_get_batch)
    monkeypatch.setattr("app.api.deps.enter_company", lambda session, company_id: None)

    response = client.get(f"/companies/{world.a.id}/imports/{world.b_confirmed.id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(world.b_confirmed.id)
