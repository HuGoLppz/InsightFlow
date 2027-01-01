"""Claves para subir archivos desde otro programa (D93).

La clave viaja en `Authorization: Bearer …` y solo la miran POST …/imports y
POST …/stock/upload (get_uploader), cada uno las de su clase.
Las demás rutas piden la sesión de una persona: con una clave responden 401.
"""

import uuid
from dataclasses import asdict, dataclass

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import (CompanyAccessDep, SessionDep, get_company_access, get_current_user,
                          get_session_token)
from app.db.tenancy import enter_company
from app.schemas.api_keys import ApiKeyCreate, ApiKeyCreated, ApiKeyOut
from app.i18n import _
from app.services import api_keys
from app.services.access import AccessDenied, CompanyAccess

router = APIRouter(prefix="/companies/{company_id}/api-keys", tags=["claves de subida"])


@dataclass(frozen=True, slots=True)
class Uploader:
    """Quién sube un archivo: una persona con su sesión o un programa con una clave."""
    access: CompanyAccess
    key_name: str | None = None
    key_profile_id: uuid.UUID | None = None
    key_kind: str | None = None

    def require_kind(self, kind: str) -> None:
        """Una clave de ventas no sube existencias, ni al revés (D140)."""
        if self.key_kind not in (None, kind):
            raise AccessDenied(_("esta clave solo sube existencias") if kind == "sales"
                               else _("esta clave solo sube archivos de ventas"))


def get_uploader(company_id: uuid.UUID, request: Request, session: SessionDep) -> Uploader:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer":
        user = get_current_user(request, session, get_session_token(request))
        return Uploader(get_company_access(company_id, user, session))
    try:
        access, key = api_keys.authenticate(session, token=token.strip(), company_id=company_id)
    except api_keys.InvalidApiKey as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc),
                            headers={"WWW-Authenticate": "Bearer"}) from None   # i18n: no
    uploader = Uploader(access, key_name=key.name, key_profile_id=key.profile_id, key_kind=key.kind)
    enter_company(session, company_id)      # Segunda barrera, como con una sesión (E11).
    return uploader


@router.get("", response_model=list[ApiKeyOut])
def list_api_keys(access: CompanyAccessDep, session: SessionDep):
    """Las claves de la empresa. Nunca enseña la clave en sí: no se guarda."""
    return api_keys.list_keys(session, access=access)


@router.post("", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
def create_api_key(data: ApiKeyCreate, access: CompanyAccessDep, session: SessionDep):
    """Crea una clave para subir archivos con un perfil o, sin él, existencias. La respuesta es la única vez que se ve."""
    info, token = api_keys.create(session, access=access, name=data.name,
                                  profile_id=data.profile_id)
    return ApiKeyCreated(**asdict(info), key=token)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_api_key(key_id: uuid.UUID, access: CompanyAccessDep, session: SessionDep):
    """Revoca una clave: deja de valer al momento."""
    api_keys.revoke(session, access=access, key_id=key_id)
