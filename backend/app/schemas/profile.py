"""Formato de los perfiles de importación en la API.

La definición es el propio ImportProfile del importador: la API valida un
perfil con exactamente las mismas reglas que se usarán al importar.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.services.imports.profile import ImportProfile


class TemplateGuideOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    steps: list[str]          # Cómo sacar el archivo del programa.
    missing: list[str]        # Lo que no habrá con ese archivo.
    untested: bool            # Sin probar con un archivo real.


class ProfileTemplateOut(BaseModel):
    key: str
    definition: ImportProfile
    guide: TemplateGuideOut | None


class ProfileSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    updated_at: datetime
    archived_at: datetime | None    # Archivado: no se ofrece al importar (D63).
    auto_confirm: bool              # Sus cargas limpias se confirman solas (D138).


class AutoConfirmIn(BaseModel):
    enabled: bool


class ProfileListItemOut(ProfileSummaryOut):
    in_use: bool    # Alguna carga lo usó: se puede archivar, no borrar.


class ProfileOut(ProfileSummaryOut):
    definition: ImportProfile
    created_at: datetime
