"""Comprobador de los idiomas de la API (D119; guía en docs/I18N.md).

Desde backend/:

    python scripts/check_i18n.py                      # Todo menos lo pendiente: lo que exige la suite.
    python scripts/check_i18n.py app/services/rfm.py  # Un archivo o una carpeta, aunque esté pendiente.
    python scripts/check_i18n.py --pending            # Cuántos textos quedan en cada archivo pendiente.
    python scripts/check_i18n.py --missing en [ruta]  # Los que faltan por traducir, en JSON para rellenar.

Falla si un texto visible no pasa por `_`, `_n`, `N_`, `texts`, `msg` o `msg_n`; si a uno le falta
su traducción o le sobra; si las variables {…} o los plurales no coinciden; y si el mismo texto se
traduce de dos formas. Lo que falta por convertir está en app/i18n/pending.txt: se quita de ahí al
convertirlo. Una línea que no se traduce lleva el comentario «# i18n: no», con el porqué.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
APP = BACKEND / "app"
CATALOGS = APP / "i18n"
PENDING = CATALOGS / "pending.txt"
LANGUAGES = ("en", "fr")

MARKS = {"_", "_n", "N_", "texts", "msg", "msg_n"}
_PLURALS = {"_n", "msg_n"}
NOT_THIS = "# i18n: no"

# Lo que no lee ningún usuario de la aplicación: quien administra el servidor, en español.
IGNORED = {
    "app/core": "configuración y registros",
    "app/db": "errores del arranque",
    "app/i18n": "los propios idiomas",
    "app/services/backup.py": "copias de seguridad, por línea de órdenes",
    "app/services/dev_seed.py": "datos de desarrollo",
    "app/services/e2e_seed.py": "datos de las pruebas",
    "app/services/demo_data.py": "la marca inventada de la demostración: son datos",
    "app/services/demo_seed.py": "scripts/seed_demo.py",
    "app/services/user_admin.py": "scripts/users.py",
    "app/services/example_data.py": "la tienda inventada de la empresa de ejemplo: son datos",
    "app/services/imports/report.py": "scripts/run_import.py",
    "app/services/shops/rows.py": "lo que se escribe en el archivo de una tienda conectada: son datos",
    "app/services/shops/shopify.py": "lo mismo, con los pedidos de Shopify",
    "app/services/shops/woocommerce.py": "lo mismo, con los de WooCommerce, y los nombres de las provincias",
    "app/worker.py": "registros del trabajador",
}

_VARIABLE = re.compile(r"\{(\w+)\}")
_SPANISH = re.compile(r"[áéíóúüñ¿¡«»ÁÉÍÓÚÑ−]")
_NAME = re.compile(r"[A-Z][a-z]+(?: [\w(%){}]+)*[.:]?")                  # «Moneda», «Ventas netas».
_WORDS = re.compile(r"[a-z]+(?: [a-z{}]+)+")                              # «ventas netas».
_LINKS = re.compile(r"(?:^| )(?:de|del|la|el|los|las|un|una|que|no|se|por|para|con|sin|en|al|es|ya|tu|hay)(?: |$)")
_SQL = re.compile(r"\b(?:SELECT|FROM|WHERE|IS (?:NOT )?NULL|IN \(|CASE|COPY|AND|OR)\b")

# Donde va una cadena que no llega al usuario.
_UNSEEN_KEYWORDS = {"description", "summary", "tags", "help", "name", "server_default",
                    "postgresql_where", "prefix", "comment"}
_UNSEEN_CALLS = {"CheckConstraint", "Index", "text", "literal", "getLogger", "TypeVar", "compile",
                 "strftime", "RuntimeError", "AssertionError", "NotImplementedError", "add_argument"}


def visible(text: str) -> bool:
    """Si parece un texto para una persona, y no una clave, un formato o SQL."""
    if not re.search(r"[A-Za-z]{2}", text) and not _SPANISH.search(text):
        return False
    if _SQL.search(text):
        return False
    return bool(_SPANISH.search(text) or _NAME.fullmatch(text) or _WORDS.fullmatch(text)
                or (" " in text and _LINKS.search(text)))


def _written(node: ast.AST) -> str | None:
    """El texto de una cadena; los huecos de un f-string, como {}."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(str(part.value) if isinstance(part, ast.Constant) else "{}" for part in node.values)
    return None


def _short(text: str, length: int = 90) -> str:
    return text[:length].replace("\n", "⏎")


def _called(node: ast.Call) -> str:
    return getattr(node.func, "id", None) or getattr(node.func, "attr", "")


class _Reader(ast.NodeVisitor):
    """Recorre un archivo: los textos marcados, los sueltos y las marcas que no funcionarían."""

    def __init__(self, name: str, lines: list[str]) -> None:
        self.name, self.lines = name, lines
        self.used: dict[str, str] = {}
        self.plurals: set[str] = set()
        self.loose: list[str] = []
        self.wrong: list[str] = []
        self._depth = 0             # Dentro de cuántas funciones.

    def _at(self, node: ast.AST) -> str:
        return f"{self.name}:{node.lineno}"

    def _excepted(self, node: ast.AST) -> bool:
        return any(NOT_THIS in line for line in self.lines[node.lineno - 1:node.end_lineno])

    # --- Lo que no se mira ---

    def _body(self, node) -> None:
        body = node.body
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            body = body[1:]         # El comentario del módulo, la clase o la función.
        for item in body:
            self.visit(item)

    def visit_Module(self, node: ast.Module) -> None:
        self._body(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        depth, self._depth = self._depth, 0
        self._body(node)
        self._depth = depth

    def visit_FunctionDef(self, node) -> None:
        for item in (*node.decorator_list, *node.args.defaults, *filter(None, node.args.kw_defaults)):
            self.visit(item)
        self._depth += 1
        self._body(node)
        self._depth -= 1
        own = list(_own_nodes(node))
        if (any(isinstance(n, ast.Name) and n.id == "_" and isinstance(n.ctx, ast.Store) for n in own)
                and any(isinstance(n, ast.Call) and _called(n) == "_" for n in own)):
            self.wrong.append(f"{self._at(node)}: en «{node.name}», «_» también es una variable, y "
                              "tapa la función: dale otro nombre")

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node: ast.Lambda) -> None:
        self._depth += 1
        self.visit(node.body)
        self._depth -= 1

    def visit_Expr(self, node: ast.Expr) -> None:
        if not isinstance(node.value, ast.Constant):        # Un comentario entre comillas.
            self.visit(node.value)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value:              # La anotación no: Literal["…"].
            self.visit(node.value)

    def visit_arg(self, node: ast.arg) -> None:
        pass

    def visit_Dict(self, node: ast.Dict) -> None:
        for key, value in zip(node.keys, node.values, strict=True):
            if not (isinstance(key, ast.Constant) and key.value == "description"):
                if key is not None:
                    self.visit(key)
                self.visit(value)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        self.visit(node.value)
        if not isinstance(node.slice, ast.Constant):        # datos["Fecha"]: es una clave.
            self.visit(node.slice)

    def visit_Assign(self, node: ast.Assign) -> None:
        if not any(getattr(target, "id", "") == "__all__" for target in node.targets):
            self.visit(node.value)

    # --- Las marcas y los textos sueltos ---

    def visit_Call(self, node: ast.Call) -> None:
        name = _called(node)
        owner = getattr(getattr(node.func, "value", None), "id", "")
        if owner in ("logger", "logging") or name in _UNSEEN_CALLS:
            return
        self.visit(node.func)
        arguments = list(node.args)
        if name in MARKS and isinstance(node.func, ast.Name):
            arguments = self._mark(name, node)
        for argument in arguments:
            self.visit(argument)
        for keyword in node.keywords:
            before = len(self.loose)
            self.visit(keyword.value)
            if name not in MARKS and keyword.arg in _UNSEEN_KEYWORDS:
                del self.loose[before:]         # Las marcas de dentro sí cuentan.

    def _mark(self, name: str, node: ast.Call) -> list[ast.AST]:
        """Apunta los textos de una marca. Devuelve los demás argumentos, que sí se miran."""
        if name in ("_", "_n") and self._depth == 0:
            self.wrong.append(f"{self._at(node)}: se traduce al importar el módulo, cuando aún no "
                              "se sabe el idioma: usa N_ o texts")
        if name == "texts":
            table = node.args[0] if node.args else None
            for value in table.values if isinstance(table, ast.Dict) else []:
                self._literal(value, plural=False)
            return node.args[1:]
        count = 2 if name in _PLURALS else 1
        for position, argument in enumerate(node.args[:count]):
            if name in _PLURALS and position == 0:
                if _written(argument) is None:
                    self.wrong.append(f"{self._at(node)}: escribe aquí las dos formas del plural")
                continue
            self._literal(argument, plural=name in _PLURALS)
        return node.args[count:]

    def _literal(self, node: ast.AST, *, plural: bool) -> None:
        if isinstance(node, ast.IfExp):
            self._literal(node.body, plural=plural)
            self._literal(node.orelse, plural=plural)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            self.used.setdefault(node.value, self._at(node))
            if plural:
                self.plurals.add(node.value)
        elif isinstance(node, ast.JoinedStr | ast.BinOp):
            self.wrong.append(f"{self._at(node)}: el texto no puede componerse: escríbelo entero, "
                              "con {variables}, y da los datos aparte")

    def _text(self, node: ast.AST) -> None:
        text = _written(node)
        if text and visible(text) and not self._excepted(node):
            self.loose.append(f"{self._at(node)}: sin traducir: «{_short(text)}»")

    visit_Constant = visit_JoinedStr = _text


def _own_nodes(function: ast.AST) -> Iterator[ast.AST]:
    """Los nodos de una función, sin entrar en otras ni en las variables de las comprensiones."""
    todo = list(ast.iter_child_nodes(function))
    while todo:
        node = todo.pop()
        yield node
        if isinstance(node, ast.comprehension):
            todo += [node.iter, *node.ifs]
        elif not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda | ast.ClassDef):
            todo += ast.iter_child_nodes(node)


def _read(path: Path, name: str) -> _Reader:
    source = path.read_text(encoding="utf-8")
    reader = _Reader(name, source.splitlines())
    reader.visit(ast.parse(source))
    return reader


def loose_texts(path: Path, name: str, _pending: set[str]) -> list[str]:
    reader = _read(path, name)
    return reader.loose + reader.wrong


# --- Los diccionarios --------------------------------------------------------------------

def catalogs(language: str) -> dict[str, dict]:
    return {path.name: json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((CATALOGS / language).glob("*.json"))}


def wrong_translations(language: str, files: dict[str, dict], used: dict[str, str],
                       plurals: set[str]) -> list[str]:
    """Lo que falta, lo que sobra y lo que no cuadra en los diccionarios de un idioma."""
    found, seen = [], {}
    for file, words in files.items():
        for text, said in words.items():
            where = f"app/i18n/{language}/{file}: «{_short(text, 70)}»"
            if text in seen and seen[text] != said:
                found.append(f"{where} se traduce de otra forma en otro archivo. Si son dos cosas "
                             "distintas, dale un contexto a una: «texto@@contexto»")
            seen[text] = said
            if text not in used:
                found.append(f"{where} ya no se usa en ningún sitio")
                continue
            forms = said.values() if isinstance(said, dict) else [said]
            if (text in plurals) != isinstance(said, dict) or (
                    isinstance(said, dict) and set(said) != {"one", "other"}):
                found.append(f"{where}: " + ("necesita sus dos formas, {\"one\": …, \"other\": …}"
                                             if text in plurals else "no es un plural: solo un texto"))
                continue
            expected = set(_VARIABLE.findall(text))
            for form in forms:
                # «1» puede decirse sin el número: «un día».
                missing = expected - set(_VARIABLE.findall(form)) - ({"n"} if text in plurals else set())
                extra = set(_VARIABLE.findall(form)) - expected
                if missing or extra or not form.strip():
                    found.append(f"{where}: las variables no son las mismas en «{_short(form, 70)}»")
    found += [f"{where}: sin traducir al {language}: «{_short(text)}»"
              for text, where in used.items() if text not in seen]
    return found


# --- Todo junto --------------------------------------------------------------------------

def pending() -> set[str]:
    lines = PENDING.read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.startswith("#")}


def _within(name: str, folders: set[str] | dict[str, str]) -> bool:
    return any(name == folder or name.startswith(folder.rstrip("/") + "/") for folder in folders)


def _files() -> dict[str, Path]:
    found = {path.relative_to(BACKEND).as_posix(): path for path in sorted(APP.rglob("*.py"))}
    return {name: path for name, path in found.items() if not _within(name, IGNORED)}


def missing(language: str, only: set[str]) -> dict[str, str | dict[str, str]]:
    """Los textos marcados que aún no tiene un idioma, con su hueco."""
    known = {text for words in catalogs(language).values() for text in words}
    found: dict[str, str | dict[str, str]] = {}
    for name, path in _files().items():
        if only and not _within(name, only):
            continue
        reader = _read(path, name)
        for text in reader.used:
            if text not in known:
                found[text] = {"one": "", "other": ""} if text in reader.plurals else ""
    return found


def problems(only: set[str] | None = None) -> list[str]:
    """Lo que hay que arreglar. Con `only`, en esos archivos o carpetas, aunque estén pendientes."""
    waiting, files = pending(), _files()
    found = [f"app/i18n/pending.txt: «{name}» no existe: quítalo" for name in sorted(waiting)
             if not (BACKEND / name).exists()]
    used: dict[str, str] = {}
    asked: dict[str, str] = {}
    plurals: set[str] = set()
    for name, path in files.items():
        reader = _read(path, name)
        used = reader.used | used
        plurals |= reader.plurals
        if _within(name, only) if only else not _within(name, waiting):
            found += reader.loose + reader.wrong
            asked = reader.used | asked
    for language in LANGUAGES:
        wrong = wrong_translations(language, catalogs(language), used, plurals)
        if only:
            wrong = [line for line in wrong if any(where in line for where in asked.values())]
        found += wrong
    return found


def main() -> int:
    arguments = [a.replace("\\", "/").rstrip("/") for a in sys.argv[1:]]
    if "--pending" in arguments:
        waiting, total = pending(), 0
        for name, path in _files().items():
            if _within(name, waiting) and (left := len(_read(path, name).loose)):
                total += left
                print(f"{left:5}  {name}")
        print(f"{total:5}  en total")
        return 0
    if "--missing" in arguments:
        language, *only = arguments[arguments.index("--missing") + 1:]
        print(json.dumps(missing(language, set(only)), ensure_ascii=False, indent=2))
        return 0
    found = problems(set(arguments) or None)
    print("\n".join(found) or "Todo traducido.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
