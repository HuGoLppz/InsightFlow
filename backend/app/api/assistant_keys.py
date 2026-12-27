"""Claves para preguntar desde un asistente de IA (D109). Solo el propietario.

Aquí se crean y se anulan, con la sesión de una persona. Donde se usan es en app/api/mcp.py.
"""

import uuid
from dataclasses import asdict

from fastapi import APIRouter, status

from app.api.deps import CompanyAccessDep, SessionDep
from app.schemas.assistant_keys import AssistantKeyCreate, AssistantKeyCreated, AssistantKeyOut
from app.services import assistant_keys

router = APIRouter(prefix="/companies/{company_id}/assistant-keys", tags=["claves de asistente"])


@router.get("", response_model=list[AssistantKeyOut])
def list_assistant_keys(access: CompanyAccessDep, session: SessionDep):
    """Las claves de la empresa. Nunca enseña la clave en sí: no se guarda."""
    return assistant_keys.list_keys(session, access=access)


@router.post("", response_model=AssistantKeyCreated, status_code=status.HTTP_201_CREATED)
def create_assistant_key(data: AssistantKeyCreate, access: CompanyAccessDep, session: SessionDep):
    """Crea una clave de solo lectura. La respuesta es la única vez que se ve."""
    info, token = assistant_keys.create(session, access=access, name=data.name,
                                        include_customers=data.include_customers)
    return AssistantKeyCreated(**asdict(info), key=token)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_assistant_key(key_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Revoca una clave: deja de valer al momento."""
    assistant_keys.revoke(session, access=access, key_id=key_id)
