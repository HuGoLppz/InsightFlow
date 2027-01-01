"""Las tiendas conectadas de una empresa (D141) y traer sus pedidos.

Una vez al día, o cuando se pide, el trabajador baja los pedidos nuevos y los que han cambiado, y
los deja como una carga más. La primera la confirma una persona; las siguientes se confirman solas
si no hay nada que mirar (imports/auto_confirm.py). Un pedido que vuelve a llegar sustituye a su
versión anterior al confirmarse la carga (imports/queue.py).

Mientras haya una carga de la tienda sin terminar o sin revisar, no se trae otra: así el orden de
las versiones no se puede torcer.
"""

from __future__ import annotations

import json
import logging
import tempfile
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.i18n import _
from app.models import BatchStatus, ImportBatch, ImportedLine, ShopConnection
from app.services import activity
from app.services.access import AccessDenied, CompanyAccess, Permission, require_access
from app.services.activity import Action
from app.services.errors import Conflict, NotFound
from app.services.imports import queue
from app.services.shops.http import Problem, ShopError, clean_address
from app.services.shops.rows import PROFILE, Order, write
from app.services.shops.shopify import SHOP, Shopify
from app.services.shops.woocommerce import WooCommerce
from app.services.storage import Storage

logger = logging.getLogger(__name__)

CLIENTS = {"woocommerce": WooCommerce, "shopify": Shopify}
NAMES = {"woocommerce": "WooCommerce", "shopify": "Shopify"}    # i18n: no
EVERY = timedelta(days=1)
RETRY = timedelta(hours=1)          # Tras un fallo, o con una carga sin revisar.
RUNNING = timedelta(minutes=30)     # Si el trabajador se corta a medias, cuándo se vuelve a probar.
SAFETY = timedelta(minutes=1)       # Se repasa el último minuto: un pedido puede aparecer con retraso.
MAX_ORDERS = 2000                   # Por vez; si hay más, el resto en la siguiente.
MAX_CONNECTIONS = 10
_UNFINISHED = (BatchStatus.QUEUED, BatchStatus.PROCESSING, BatchStatus.PENDING_REVIEW)


class ConnectionsDisabled(Conflict):
    def __init__(self) -> None:
        super().__init__(_("esta instalación no tiene activadas las conexiones con tiendas (CONNECTIONS_KEY)"))


class CannotConnect(Conflict):
    def __init__(self, problem: Problem) -> None:
        super().__init__({
            Problem.CREDENTIALS: _("la tienda no acepta esa clave, o la clave no tiene permiso para ver pedidos"),
            Problem.NOT_FOUND: _("en esa dirección no está la tienda, o no tiene activada la API. Escribe la "
                                 "dirección final, sin redirecciones"),
            Problem.UNREACHABLE: _("no se puede conectar con esa dirección. Comprueba que está bien escrita"),
            Problem.BUSY: _("la tienda pide que se espere: prueba dentro de unos minutos"),
        }.get(problem, _("la tienda ha respondido algo que no se entiende")))


@dataclass(frozen=True, slots=True)
class ConnectionInfo:
    id: uuid.UUID
    platform: str
    address: str
    orders_since: date
    last_ok_at: datetime | None
    next_run_at: datetime
    problem: str | None
    waiting_batch: uuid.UUID | None     # La carga que hay que revisar para que siga.


def cipher_from_settings(settings: Settings) -> Fernet | None:
    key = settings.connections_key
    return Fernet(key.get_secret_value().strip()) if key else None


def connect(session: Session, *, access: CompanyAccess, platform: str, address: str, key: str, secret: str,
            orders_since: date, cipher: Fernet | None, clients=None) -> ConnectionInfo:
    """Comprueba la clave con la tienda y la guarda cifrada. Si ya estaba, le cambia la clave.

    Hace commit, también antes de preguntar a la tienda: puede tardar."""
    _require(access)
    if cipher is None:
        raise ConnectionsDisabled()
    address = clean_address(address)
    if platform == "shopify" and not SHOP.fullmatch(address):
        raise ValueError(_("la dirección de Shopify es la que acaba en .myshopify.com"))
    if orders_since > date.today() + timedelta(days=1):
        raise ValueError(_("la fecha no puede ser futura"))
    count = session.scalar(select(func.count()).where(ShopConnection.company_id == access.company_id))
    if count >= MAX_CONNECTIONS:
        raise Conflict(_("ya hay {count} tiendas conectadas, que es el máximo", count=MAX_CONNECTIONS))
    session.commit()
    credentials = {"key": key, "secret": secret}
    try:
        (clients or CLIENTS)[platform](address, credentials).check()
    except ShopError as error:
        raise CannotConnect(error.problem) from None
    values = {"credentials": cipher.encrypt(json.dumps(credentials).encode()).decode(),
              "created_by": access.user_id, "problem": None, "next_run_at": func.now()}
    id_ = session.scalar(
        insert(ShopConnection)
        .values(company_id=access.company_id, platform=platform, address=address, orders_since=orders_since, **values)
        .on_conflict_do_update(index_elements=["company_id", "platform", "address"], set_=values)
        .returning(ShopConnection.id))
    _record(session, access, Action.SHOP_CONNECTED, address)
    session.commit()
    return _info(session, access, id_)


def list_connections(session: Session, *, access: CompanyAccess) -> list[ConnectionInfo]:
    _require(access)
    waiting = dict(session.execute(
        select(ImportBatch.connection_id, ImportBatch.id)
        .where(ImportBatch.company_id == access.company_id, ImportBatch.connection_id.is_not(None),
               ImportBatch.status == BatchStatus.PENDING_REVIEW)).all())
    return [ConnectionInfo(c.id, c.platform, c.address, c.orders_since, c.last_ok_at, c.next_run_at, c.problem,
                           waiting.get(c.id))
            for c in session.scalars(select(ShopConnection).where(ShopConnection.company_id == access.company_id)
                                     .order_by(ShopConnection.created_at, ShopConnection.id)
                                     .execution_options(populate_existing=True))]


def fetch_now(session: Session, *, access: CompanyAccess, connection_id: uuid.UUID,
              everything: bool = False) -> ConnectionInfo:
    """Que el trabajador la mire ya. Con `everything`, todos los pedidos desde su fecha, otra vez:
    sirve tras revertir o descartar una carga suya. Hace commit."""
    _require(access)
    connection = _get(session, access, connection_id)
    connection.next_run_at = func.now()
    if everything:
        connection.synced_until = None
        _record(session, access, Action.SHOP_REFETCHED, connection.address)
    session.commit()
    return _info(session, access, connection_id)


def disconnect(session: Session, *, access: CompanyAccess, connection_id: uuid.UUID) -> None:
    """Olvida la tienda y su clave. Las ventas ya traídas se quedan. Hace commit."""
    _require(access)
    connection = _get(session, access, connection_id)
    _record(session, access, Action.SHOP_DISCONNECTED, connection.address)
    session.delete(connection)
    session.commit()


def _require(access: CompanyAccess) -> None:
    access.require(Permission.MANAGE_COMPANY)
    access.require(Permission.IMPORT)


def _get(session: Session, access: CompanyAccess, connection_id: uuid.UUID) -> ShopConnection:
    found = session.scalar(select(ShopConnection).where(ShopConnection.id == connection_id,
                                                        ShopConnection.company_id == access.company_id))
    if found is None:
        raise NotFound(_("esta conexión no existe"))
    return found


def _info(session: Session, access: CompanyAccess, connection_id: uuid.UUID) -> ConnectionInfo:
    return next(c for c in list_connections(session, access=access) if c.id == connection_id)


def _record(session: Session, access: CompanyAccess, action: Action, target: str) -> None:
    activity.record(session, company_id=access.company_id, user_id=access.user_id, action=action, target=target)


# --- El trabajador ----------------------------------------------------------------

def sync_next(session: Session, *, storage: Storage | Path, cipher: Fernet, now: datetime | None = None,
              clients: dict[str, Callable] | None = None) -> uuid.UUID | None:
    """Trae los pedidos de la tienda a la que le toca. Devuelve cuál, o None si a ninguna.

    La reserva antes de llamar a la tienda, para que otro trabajador no haga lo mismo y para no
    tener la base de datos esperando. Hace commit."""
    now = now or datetime.now(timezone.utc)
    connection = session.scalars(
        select(ShopConnection).where(ShopConnection.next_run_at <= now)
        .order_by(ShopConnection.next_run_at, ShopConnection.id).limit(1)
        .with_for_update(skip_locked=True).execution_options(populate_existing=True)).first()
    if connection is None:
        session.commit()
        return None
    id_ = connection.id
    unfinished = session.scalar(select(func.count()).where(ImportBatch.connection_id == id_,
                                                           ImportBatch.status.in_(_UNFINISHED)))
    connection.next_run_at = now + (RETRY if unfinished else RUNNING)
    session.commit()
    if unfinished:
        return id_
    try:
        more = _sync(session, connection, storage, cipher, now, clients or CLIENTS)
        _finish(session, id_, problem=None, last_ok_at=now, next_run_at=now + (RETRY if more else EVERY))
    except (ShopError, AccessDenied, queue.TooManyImports) as error:
        session.rollback()
        problem = (error.problem if isinstance(error, ShopError) else
                   Problem.NO_PERMISSION if isinstance(error, AccessDenied) else Problem.BUSY)
        again = EVERY if problem in (Problem.CREDENTIALS, Problem.NO_PERMISSION) else RETRY
        _finish(session, id_, problem=problem.value, next_run_at=now + again)
        logger.warning("Conexión %s: no se han traído los pedidos (%s)", id_, problem.value,
                       extra={"connection_id": id_, "problem": problem.value})
    return id_


def _finish(session: Session, connection_id: uuid.UUID, **values) -> None:
    session.execute(update(ShopConnection).where(ShopConnection.id == connection_id).values(**values))
    session.commit()


def _sync(session: Session, connection: ShopConnection, storage: Storage | Path, cipher: Fernet,
          now: datetime, clients: dict[str, Callable]) -> bool:
    """Baja los pedidos y los deja en cola. Devuelve si quedan más por traer."""
    if connection.created_by is None:
        raise ShopError(Problem.NO_PERMISSION)
    access = require_access(session, user_id=connection.created_by, company_id=connection.company_id)
    _require(access)
    try:
        credentials = json.loads(cipher.decrypt(connection.credentials.encode()))
    except InvalidToken:        # Han cambiado CONNECTIONS_KEY.
        raise ShopError(Problem.CREDENTIALS) from None
    id_, platform, address, before = connection.id, connection.platform, connection.address, connection.synced_until
    since = connection.orders_since
    session.commit()            # Sin transacción abierta mientras responde la tienda.

    client = clients[platform](address, credentials)
    found: dict[str, Order] = {}            # Si un pedido cambia mientras, vale la última versión.
    reached, more = before, False
    for order in client.orders(since=since, after=before - SAFETY if before else None):
        found.pop(order.id, None)
        found[order.id] = order
        reached = max(reached or order.modified, order.modified)
        if len(found) >= MAX_ORDERS and (before is None or order.modified > before):
            more = True
            break
    fresh = list(found.values())
    if before is not None:          # Los del minuto repasado, solo si no se habían visto.
        known = set(session.scalars(
            select(ImportedLine.document_id).distinct()
            .join(ImportBatch, ImportBatch.id == ImportedLine.import_batch_id)
            .where(ImportBatch.connection_id == id_, ImportedLine.company_id == access.company_id,
                   ImportedLine.document_id.in_([o.shared["document_id"] for o in fresh
                                                 if o.modified <= before]))))
        fresh = [o for o in fresh if o.modified > before or o.shared["document_id"] not in known]
        session.commit()
    if fresh:
        with tempfile.TemporaryDirectory(prefix="insightflow-") as folder:
            path = Path(folder) / "pedidos.csv"
            write(fresh, path)
            queue.enqueue_import(
                session, access=access, path=path, profile=PROFILE, storage=storage, allow_duplicate_file=True,
                original_filename=f"{NAMES[platform]} {address} {now:%Y-%m-%d}.csv", connection_id=id_)
        logger.info("Conexión %s: %s pedidos traídos", id_, len(fresh),
                    extra={"connection_id": id_, "orders": len(fresh)})
    _finish(session, id_, synced_until=reached)
    return more
