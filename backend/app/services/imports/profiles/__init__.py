"""Perfiles incluidos con la aplicación, guardados como JSON en esta carpeta.

Un perfil es un dato, no código (carencia 9): se puede crear o modificar sin
programar, editando o copiando uno de estos archivos. En la Etapa 2 los perfiles
de cada empresa se guardarán en la base de datos con este mismo formato.
"""

from pathlib import Path

from app.i18n import _
from app.services.imports.profile import ImportProfile, load_profile

PROFILES_DIR = Path(__file__).resolve().parent


def builtin_profile_names() -> list[str]:
    return sorted(path.stem for path in PROFILES_DIR.glob("*.json"))


def load_builtin_profile(name: str) -> ImportProfile:
    path = PROFILES_DIR / f"{name}.json"
    if not path.exists():
        available = ", ".join(builtin_profile_names())
        raise ValueError(_("no existe el perfil «{name}». Disponibles: {available}",
                           name=name, available=available))
    return load_profile(path)
