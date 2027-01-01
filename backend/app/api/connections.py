"""Conexiones con tiendas de internet (D141). Propietario y administradores."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from app.api.analysis import or_422
from app.api.deps import CompanyAccessDep, SessionDep
from app.core.config import get_settings
from app.services.shops import connections

router = APIRouter(prefix="/companies/{company_id}/connections", tags=["conexiones"])

Key = Annotated[SecretStr, Field(min_length=1, max_length=500)]


class ConnectionIn(BaseModel):
    platform: Literal["woocommerce", "shopify"]
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    key: Key            # WooCommerce: la clave de cliente. Shopify: el identificador de la aplicación.
    secret: Key
    orders_since: date


class ConnectionOut(BaseModel):
    """Nunca lleva la clave."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    platform: Literal["woocommerce", "shopify"]
    address: str
    orders_since: date
    last_ok_at: datetime | None
    next_run_at: datetime
    problem: Literal["credentials", "not_found", "unreachable", "busy", "unexpected", "no_permission"] | None
    waiting_batch: uuid.UUID | None


class ConnectionsOut(BaseModel):
    available: bool         # Si la instalación las tiene activadas (CONNECTIONS_KEY).
    items: list[ConnectionOut]


def get_shop_clients() -> dict:
    """Con qué se habla con cada tienda. Las pruebas lo sustituyen."""
    return connections.CLIENTS


@router.get("", response_model=ConnectionsOut)
def list_shop_connections(access: CompanyAccessDep, session: SessionDep):
    """Las tiendas conectadas y cómo fue la última vez."""
    return {"available": connections.cipher_from_settings(get_settings()) is not None,
            "items": connections.list_connections(session, access=access)}


@router.post("", response_model=ConnectionOut, status_code=status.HTTP_201_CREATED)
def connect_shop(data: ConnectionIn, access: CompanyAccessDep, session: SessionDep,
                 clients: Annotated[dict, Depends(get_shop_clients)]):
    """Conecta una tienda, tras comprobar la clave con ella. Si ya estaba, cambia su clave."""
    return or_422(lambda: connections.connect(
        session, access=access, platform=data.platform, address=data.address,
        key=data.key.get_secret_value().strip(), secret=data.secret.get_secret_value().strip(),
        orders_since=data.orders_since, cipher=connections.cipher_from_settings(get_settings()), clients=clients))


@router.post("/{connection_id}/fetch", response_model=ConnectionOut)
def fetch_shop_now(connection_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep,
                   everything: bool = False):
    """Trae los pedidos en cuanto pueda; con `everything`, todos otra vez desde la fecha elegida."""
    return connections.fetch_now(session, access=access, connection_id=connection_id, everything=everything)


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_shop(connection_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Olvida la tienda y su clave. Las ventas que ya se trajeron se quedan."""
    connections.disconnect(session, access=access, connection_id=connection_id)
