"""La parte de la documentación técnica que sale del propio código.

Escribe en la salida un JSON con trozos de HTML, que generar.mjs pone en tecnica.html:
endpoints, tablas, módulos del backend y del frontend, configuración, migraciones, scripts,
tests y decisiones. No se conecta a la base de datos ni lee .env.

La ejecuta generar.mjs con el Python del entorno virtual del backend y la carpeta del
código como parámetro: una copia del último commit, no la carpeta de trabajo.
"""

import ast
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend" / "src"
sys.path.insert(0, str(BACKEND))


# --- Texto ---------------------------------------------------------------------------------

def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"`+([^`]+)`+", r"<code>\1</code>", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)


def blocks(text: str) -> str:
    """Párrafos, listas y ejemplos con sangría de un comentario, en HTML."""
    out: list[str] = []
    for chunk in re.split(r"\n\s*\n", text.strip()):
        lines = chunk.splitlines()
        if all(line.startswith("    ") for line in lines if line.strip()):
            out.append(f"<pre>{html.escape(chr(10).join(line[4:] for line in lines))}</pre>")
            continue
        paragraph: list[str] = []
        items: list[list[str]] = []
        for line in lines:
            if match := re.match(r"\s*(?:[-*]|\d+\.)\s+(.*)", line):
                items.append([match[1]])
            elif items:
                items[-1].append(line.strip())
            else:
                paragraph.append(line.strip())
        if paragraph:
            out.append(f"<p>{inline(' '.join(paragraph))}</p>")
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(' '.join(item))}</li>" for item in items) + "</ul>")
    return "".join(out)


def first_paragraph(text: str | None) -> str:
    return inline(" ".join(re.split(r"\n\s*\n", (text or "").strip())[0].split()))


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def table(head: list[str], rows: list[list[str]], css: str = "") -> str:
    return (f'<table class="{css}"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head)
            + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
            + "</tbody></table>")


def code(text: str) -> str:
    # Los puntos de corte permiten partir rutas y nombres largos en una columna estrecha.
    return f"<code>{re.sub(r'([/_.])', r'\1<wbr>', html.escape(text, quote=False))}</code>"


# --- Módulos -------------------------------------------------------------------------------

index: list[dict] = []      # Archivo o tabla → ancla, para el índice alfabético del final.


def entry(path: str, lines: int, doc: str, members: list[tuple[str, str]]) -> str:
    anchor = "f-" + slug(path)
    index.append({"name": path.rsplit("/", 1)[-1], "where": path.rsplit("/", 1)[0], "id": anchor})
    body = "".join(f"<dt>{sig}</dt><dd>{text}</dd>" for sig, text in members)
    return (f'<article class="module"><h4 id="{anchor}">{html.escape(path.rsplit("/", 1)[-1])}'
            f'<span>{html.escape(path)} · {lines} líneas</span></h4>'
            f'{blocks(doc) if doc else ""}{f"<dl>{body}</dl>" if body else ""}</article>')


def signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args = node.args
    names = [a.arg for a in args.posonlyargs + args.args if a.arg not in ("self", "cls")]
    if args.vararg:
        names.append("*" + args.vararg.arg)
    elif args.kwonlyargs:
        names.append("*")
    names += [a.arg for a in args.kwonlyargs]
    if args.kwarg:
        names.append("**" + args.kwarg.arg)
    returns = f" → {ast.unparse(node.returns)}" if node.returns else ""
    return f"<b>{html.escape(node.name)}</b>({html.escape(', '.join(names))}){html.escape(returns)}"


def python_module(path: Path) -> str:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    members = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and not node.name.startswith("_"):
            route = next((d for d in node.decorator_list
                          if isinstance(d, ast.Call) and "router" in ast.unparse(d.func)), None)
            tag = ""
            if route:
                verb = ast.unparse(route.func).rsplit(".", 1)[-1].upper()
                where = ast.literal_eval(route.args[0]) if route.args else ""
                tag = f' <i>{verb} {html.escape(where) or "/"}</i>'
            members.append((signature(node) + tag, first_paragraph(ast.get_docstring(node))))
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            bases = ", ".join(ast.unparse(b) for b in node.bases)
            text = first_paragraph(ast.get_docstring(node))
            fields = [n.target.id for n in node.body
                      if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)
                      and not n.target.id.startswith("_")]
            fields += [t.id for n in node.body if isinstance(n, ast.Assign)
                       for t in n.targets if isinstance(t, ast.Name) and t.id.isupper()]
            methods = [n.name for n in node.body
                       if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
            if fields:
                text += f' <span class="fields">Campos: {", ".join(html.escape(f) for f in fields)}.</span>'
            if methods:
                text += f' <span class="fields">Métodos: {", ".join(f"{m}()" for m in methods)}.</span>'
            members.append((f"<em>class</em> <b>{node.name}</b>{f'({html.escape(bases)})' if bases else ''}", text))
    return entry(path.relative_to(ROOT).as_posix(), source.count("\n"), ast.get_docstring(tree) or "", members)


def comment_text(raw: str) -> str:
    raw = re.sub(r"^/\*\*?|\*/$", "", raw.strip())
    return "\n".join(re.sub(r"^\s*(\*|//) ?", "", line).rstrip() for line in raw.splitlines()).strip()


EXPORT = re.compile(
    r"(?P<doc>/\*\*(?:(?!\*/).)*?\*/\s*\n|(?:^//[^\n]*\n)+)?"
    r"^export (?:default )?(?P<kind>async function|function|const|class|type|interface) (?P<name>\w+)"
    r"(?P<args>\([^)]*\))?", re.S | re.M)


# Los archivos sin ningún comentario que los describa en el código.
UNDOCUMENTED = {
    "api/ApiContext.tsx": "Da el cliente de la API a toda la aplicación.",
    "main.tsx": "Arranque: monta la aplicación en la página, con TanStack Query y las direcciones.",
    "test/setup.ts": "Preparación común de los tests de Vitest.",
}


def typescript_module(path: Path) -> str:
    source = path.read_text(encoding="utf-8")
    header = re.match(r"\s*(/\*\*.*?\*/)", source, re.S)
    members = []
    for match in EXPORT.finditer(source):
        kind, name = match["kind"].removeprefix("async "), match["name"]
        # El comentario inicial del archivo no es el de lo primero que exporta.
        own = match["doc"] and not (header and match.start("doc") <= header.end() - 3
                                    and "import" not in source[:match.start("name")])
        doc = first_paragraph(comment_text(match["doc"])) if own else ""
        label = {"function": "", "const": "const ", "class": "class ", "type": "type ",
                 "interface": "interface "}[kind]
        is_component = kind == "function" and name[0].isupper()
        shown = f"&lt;<b>{name}</b>&gt;" if is_component else f"<em>{label}</em><b>{name}</b>"
        if kind == "function" and not is_component:
            shown += "()"
        members.append((shown, doc))
    doc = comment_text(header[1]) if header else UNDOCUMENTED.get(path.relative_to(FRONTEND).as_posix(), "")
    return entry(path.relative_to(ROOT).as_posix(), source.count("\n"), doc, members)


def powershell_module(path: Path) -> str:
    source = path.read_text(encoding="utf-8-sig")
    return entry(path.relative_to(ROOT).as_posix(), source.count("\n"),
                 source.split("<#", 1)[1].split("#>", 1)[0].strip(), [])


def modules(paths: list[Path], render) -> str:
    return "".join(render(p) for p in paths)


def python_files(folder: str) -> list[Path]:
    return [p for p in sorted((BACKEND / folder).glob("*.py"))
            if p.name != "__init__.py" or len(p.read_text(encoding="utf-8")) > 400]


def frontend_files(folder: str, recursive: bool = False) -> list[Path]:
    found = (FRONTEND / folder).rglob("*.ts*") if recursive else (FRONTEND / folder).glob("*.ts*")
    return sorted(p for p in found
                  if not re.search(r"\.test\.tsx?$", p.name) and p.name != "schema.d.ts")


# --- API -----------------------------------------------------------------------------------

PUBLIC = {"/health", "/auth/login", "/auth/login/code", "/auth/logout", "/auth/signup", "/auth/signup/confirm",
          "/report-unsubscribe", "/report-unsubscribe/info",
          "/auth/password/forgot", "/auth/password/reset",
          "/invitations/info", "/invitations/register", "/invitations/accept"}


def permission(method: str, path: str) -> str:
    """El permiso que exige cada endpoint. Lo comprueba el servicio (app/services/access.py)."""
    if path in PUBLIC:
        return "público"
    if path == "/mcp":
        return "clave de asistente"
    if not path.startswith("/companies/{company_id}"):
        return "sesión"
    rest = path.removeprefix("/companies/{company_id}")
    reading = method == "GET"
    if rest in ("/deletion", "/example"):
        return "delete_company"
    if rest == "":
        return "view" if reading else "manage_company"
    if rest == "/membership":
        return "ser miembro"
    if rest.startswith(("/members", "/invitations")):
        return "manage_members"
    if rest == "/data-download":
        return "download_all"
    if rest.startswith("/api-keys") or rest == "/targets" and not reading:
        return "manage_company"
    if rest.startswith("/assistant-keys"):
        return "manage_assistants"
    if rest == "/benchmark" and not reading:
        return "manage_members"
    if "/contacts" in rest:
        return "export_contacts"
    if rest == "/activity":
        return "view_activity"
    if rest.startswith("/merges") and rest != "/merges/group":
        return "merge_codes"
    if rest.startswith("/notes") and not reading:
        return "write_notes"
    if rest.startswith("/report-downloads") and method == "PUT":
        return "export"
    if rest.startswith("/stock/snapshots") and method == "DELETE":
        return "revert"
    if rest.startswith("/stock") and method == "POST":
        return "import"
    if rest.startswith("/profiles"):
        return "view" if reading else "manage_profiles"
    if rest.endswith("/export"):
        return "export"
    if rest.endswith("/revert"):
        return "revert"
    if rest.startswith("/imports") and not reading:
        return "import"
    return "view"


def api() -> tuple[str, int]:
    spec = json.loads((FRONTEND / "api" / "openapi.json").read_text(encoding="utf-8"))
    schemas = spec["components"]["schemas"]

    def name_of(schema: dict) -> str:
        if "$ref" in schema:
            return schema["$ref"].rsplit("/", 1)[-1]
        if "anyOf" in schema:
            return " | ".join(name_of(s) for s in schema["anyOf"] if s.get("type") != "null")
        if schema.get("type") == "array":
            return name_of(schema["items"]) + "[]"
        if "enum" in schema:
            return " | ".join(map(str, schema["enum"]))
        return schema.get("format") or schema.get("type", "")

    def fields(schema: dict) -> str:
        target = schemas.get(name_of(schema).removesuffix("[]"), {})
        required = set(target.get("required", []))
        return ", ".join(f"{html.escape(k)}{'' if k in required else '?'}" for k in target.get("properties", {}))

    groups: dict[str, list[str]] = {}
    total = 0
    for path, operations in spec["paths"].items():
        for method, op in operations.items():
            total += 1
            method = method.upper()
            params = [f"{p['name']}{'' if p.get('required') else '?'}: {name_of(p['schema'])}"
                      for p in op.get("parameters", []) if p["in"] == "query"]
            content = op.get("requestBody", {}).get("content", {})
            body = next(iter(content.values()))["schema"] if content else None
            ok = next((r for c, r in op["responses"].items() if c.startswith("2")), {})
            status = next((c for c in op["responses"] if c.startswith("2")), "")
            answer = next(iter(ok.get("content", {}).values()), {}).get("schema", {})
            rows = []
            if params:
                rows.append(("Parámetros", ", ".join(code(p) for p in params)))
            if body:
                rows.append(("Cuerpo", f"{'formulario' if 'multipart/form-data' in content else code(name_of(body))}: {fields(body)}"))
            shown = name_of(answer) if answer else ""
            rows.append(("Respuesta", f"{status} {code(shown) + ': ' + fields(answer) if shown and fields(answer) else code(shown) if shown else 'sin cuerpo'}"))
            detail = "".join(f"<div><span>{k}</span> {v}</div>" for k, v in rows)
            anchor = "e-" + slug(f"{method}-{path}")
            index.append({"name": f"{method} {path}", "where": "endpoint", "id": anchor})
            groups.setdefault((op.get("tags") or ["estado"])[0], []).append(
                f'<div class="endpoint" id="{anchor}"><p class="route"><b class="{method.lower()}">{method}</b> '
                f'{code(path)}<span class="perm">{permission(method, path)}</span></p>'
                f'{f"<p>{first_paragraph(op.get("description"))}</p>" if op.get("description") else ""}{detail}</div>')
    out = "".join(f'<h3 id="api-{slug(tag)}">{html.escape(tag.capitalize())}</h3>{"".join(items)}'
                  for tag, items in groups.items())
    return out, total


# --- Base de datos -------------------------------------------------------------------------

def column_notes() -> dict[tuple[str, str], str]:
    """Las notas de cada columna, de las tablas de docs/DATA_MODEL.md."""
    notes, current = {}, None
    for line in (ROOT / "docs" / "DATA_MODEL.md").read_text(encoding="utf-8").splitlines():
        if match := re.match(r"### `(\w+)`", line):
            current = match[1]
        elif line.startswith("#"):
            current = None
        elif current and line.startswith("| `"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            for column in re.findall(r"`(\w+)`", cells[0]):
                # «Debajo» es de aquel documento; aquí los estados están en su propio apartado.
                notes[current, column] = inline(cells[-1].replace(", debajo", ""))
    return notes


def database() -> tuple[str, int]:
    from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateIndex

    from app.models import Base

    notes, out = column_notes(), []
    dialect = postgresql.dialect()
    for item in sorted(Base.metadata.tables.values(), key=lambda t: t.name):
        rows = []
        for col in item.columns:
            key = " <b>PK</b>" if col.primary_key else ""
            rows.append([code(col.name) + key, code(col.type.compile(dialect).lower()),
                         "sí" if col.nullable else "no", notes.get((item.name, col.name), "")])
        rules = []
        for c in sorted(item.constraints, key=lambda c: str(c.name)):
            if isinstance(c, ForeignKeyConstraint):
                target = c.elements[0].target_fullname.rsplit(".", 1)[0]
                rules.append(f"Clave foránea: {code(', '.join(c.column_keys))} → {code(target)}"
                             + (f", al borrar: {c.ondelete}" if c.ondelete else ""))
            elif isinstance(c, UniqueConstraint):
                rules.append(f"Único: {code(', '.join(col.name for col in c.columns))}")
            elif isinstance(c, CheckConstraint):
                rules.append(f"CHECK {code(str(c.name))}")
        for i in sorted(item.indexes, key=lambda i: str(i.name)):
            sql = str(CreateIndex(i).compile(dialect=dialect)).split(" ON ", 1)[1].replace("\n", " ")
            rules.append(f"Índice {code(str(i.name))}{' único' if i.unique else ''}: {code(sql)}")
        anchor = "t-" + slug(item.name)
        index.append({"name": item.name, "where": "tabla", "id": anchor})
        out.append(f'<h3 id="{anchor}"><code>{item.name}</code></h3>'
                   + table(["Columna", "Tipo", "Nulo", "Notas"], rows, "columns")
                   + '<ul class="rules">' + "".join(f"<li>{r}</li>" for r in rules) + "</ul>")
    return "".join(out), len(Base.metadata.tables)


def migrations() -> str:
    rows = []
    for path in sorted((BACKEND / "migrations" / "versions").glob("*.py")):
        lines = (ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or "").splitlines()
        revision = next(line.split(":")[1].strip() for line in lines if line.startswith("Revision ID"))
        rows.append(["/".join(reversed(path.name[:10].split("_"))), code(revision), inline(lines[0])])
    return table(["Fecha", "Revisión", "Qué cambia"], rows)


# --- Configuración, scripts, tests y decisiones --------------------------------------------

def configuration() -> str:
    source = (BACKEND / "app" / "core" / "config.py").read_text(encoding="utf-8")
    body = source.split("class Settings", 1)[1].split("@model_validator", 1)[0].split("    )\n", 1)[1]
    rows, note = [], []
    for line in body.splitlines():
        if line.strip().startswith("# "):
            note.append(line.strip()[2:])
        elif match := re.match(r"\s+(\w+): (.+?)(?: = (.+?))?(?:\s{2,}# (.*))?$", line):
            name, kind, default, own = match.groups()
            field = re.match(r"Field\(([^,)]+)", default or "")
            value = (field[1] if field else default or "").removeprefix("ROOT_DIR / ").strip('"')
            kind = {"Path": "carpeta", "SecretStr": "secreto", "str": "texto", "int": "entero", "float": "número",
                    "bool": "sí o no"}.get(kind.removesuffix(" | None"), kind)
            if options := re.findall(r'"(\w+)"', kind):
                kind = " o ".join(code(o) for o in options)
            shown = ("<b>obligatoria</b>" if default is None else "vacío" if value == "None"
                     else code(value.lower() if kind == "sí o no" else value))
            rows.append([code(name.upper()), kind, shown, inline(" ".join([*note, *filter(None, [own])]))])
            note = []
    return table(["Variable", "Tipo", "Por defecto", "Para qué"], rows, "config")


def tests() -> str:
    rows = []
    for path in sorted((BACKEND / "tests").rglob("test_*.py")):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        rows.append([code(path.relative_to(BACKEND / "tests").as_posix()),
                     first_paragraph(ast.get_docstring(tree))])
    return table(["Archivo", "Qué prueba"], rows, "tests")


def decisions() -> str:
    rows = []
    for line in (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8").splitlines():
        if match := re.match(r"### ([DT]\d+) · (\d{4})-(\d\d)-(\d\d) · (.*)", line):
            title = re.sub(r"^(Aprobada|Tomada por el asistente, revisable|Elegida por el usuario|"
                           r"Recomendada por el asistente, revisable): ", "", match[5])
            rows.append([f"<b>{match[1]}</b>", f"{match[4]}/{match[3]}/{match[2]}",
                         inline(title[0].upper() + title[1:])])
    return table(["Id.", "Fecha", "Decisión"], rows, "decisions")


def main() -> None:
    endpoints, endpoint_count = api()
    tables, table_count = database()
    imports = "app/services/imports"
    parts = {
        "endpoints": endpoints,
        "endpoint_count": str(endpoint_count),
        "tablas": tables,
        "table_count": str(table_count),
        "migraciones": migrations(),
        "configuracion": configuration(),
        "backend_raiz": modules(python_files("app") + python_files("app/core") + python_files("app/db") + python_files("app/i18n"), python_module),
        "backend_api": modules(python_files("app/api"), python_module),
        "backend_esquemas": modules(python_files("app/schemas"), python_module),
        "backend_modelos": modules(python_files("app/models"), python_module),
        "backend_servicios": modules(python_files("app/services"), python_module),
        "backend_importacion": modules(python_files(imports) + python_files(f"{imports}/profiles"), python_module),
        "scripts": modules(python_files("scripts"), python_module)
        + modules(sorted((BACKEND / "scripts").glob("*.ps1")), powershell_module),
        "frontend_base": modules(frontend_files("."), typescript_module),
        "frontend_api": modules(frontend_files("api"), typescript_module),
        "frontend_i18n": modules(frontend_files("i18n"), typescript_module),
        "frontend_pwa": modules(frontend_files("pwa"), typescript_module),
        "frontend_landing": modules(frontend_files("landing", recursive=True), typescript_module),
        "frontend_componentes": modules(frontend_files("components"), typescript_module),
        "frontend_pruebas": modules(frontend_files("test"), typescript_module),
        "tests": tests(),
        "decisiones": decisions(),
    }
    for folder in sorted(p.name for p in (FRONTEND / "features").iterdir() if p.is_dir()):
        parts[f"features_{folder}"] = modules(frontend_files(f"features/{folder}"), typescript_module)
    parts["indice"] = sorted(index, key=lambda item: item["name"].lower())
    sys.stdout.buffer.write(json.dumps(parts, ensure_ascii=False).encode())


if __name__ == "__main__":
    main()
