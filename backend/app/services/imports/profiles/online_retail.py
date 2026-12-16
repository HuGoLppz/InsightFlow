"""Perfil del dataset Online Retail (UCI), cargado desde online_retail.json.

Cada valor del JSON corresponde a una regla de docs/IMPORT_FORMAT.md §3 y a una
decisión de docs/DECISIONS.md. Si se cambia algo allí, hay que actualizar esos
documentos.
"""

from app.services.imports.profiles import load_builtin_profile

ONLINE_RETAIL = load_builtin_profile("online_retail")
