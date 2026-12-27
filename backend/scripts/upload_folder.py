"""Sube a InsightFlow los archivos nuevos de una carpeta (D93).

Es un ejemplo para programarlo a diario; las instrucciones, en docs/AUTOMATIC_IMPORT.md.
Solo usa la biblioteca estándar de Python (3.9 o posterior): se puede copiar a otro equipo.

    python upload_folder.py CARPETA --url https://…/api/companies/…/imports

La clave se lee de la variable de entorno INSIGHTFLOW_API_KEY, nunca de la línea de órdenes:
ahí la verían otros programas del equipo y quedaría en el historial.

Cada archivo .csv o .xlsx se envía una vez: en la propia carpeta queda una lista de los ya
enviados, por su contenido. Las cargas quedan pendientes de revisar en InsightFlow.

Termina con 0 si todo fue bien, 1 si algún archivo no se pudo enviar (se reintentará la
próxima vez) y 2 si no puede enviar nada (sin clave, clave no válida o dirección mal escrita).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

KEY_VARIABLE = "INSIGHTFLOW_API_KEY"
SUFFIXES = (".csv", ".xlsx")
STATE_FILE = ".insightflow_enviados.json"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib repetiría la cabecera con la clave en la dirección a la que le manden."""

    def redirect_request(self, *args, **kwargs):
        return None


def send(url: str, key: str, name: str, content: bytes) -> tuple[int, str]:
    """El código de la respuesta (0 si no la hubo) y su mensaje."""
    boundary = uuid.uuid4().hex
    safe_name = name.replace('"', "_").replace("\r", "_").replace("\n", "_")
    body = (f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{safe_name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n").encode()
    body += content + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {key}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "insightflow-upload-folder"})
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=120) as response:
            return response.status, ""
    except urllib.error.HTTPError as error:
        try:
            detail = str(json.loads(error.read())["detail"])
        except (ValueError, KeyError, TypeError):
            detail = error.reason
        return error.code, detail
    except (urllib.error.URLError, OSError) as error:
        return 0, f"no se puede conectar: {getattr(error, 'reason', error)}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sube a InsightFlow los archivos nuevos de una carpeta.")
    parser.add_argument("folder", type=Path, help="carpeta con los archivos de ventas")
    parser.add_argument("--url", required=True, help="dirección de subida que enseña «Ajustes»")
    parser.add_argument("--min-age", type=int, default=60,
                        help="segundos sin cambios antes de enviar un archivo (60)")
    args = parser.parse_args(argv)

    key = os.environ.get(KEY_VARIABLE, "").strip()
    address = urllib.parse.urlsplit(args.url)
    if not key:
        print(f"Falta la clave: ponla en la variable de entorno {KEY_VARIABLE}.")
        return 2
    if not (address.scheme == "https"
            or address.scheme == "http" and address.hostname in LOCAL_HOSTS):
        print("La dirección tiene que empezar por https:// para que la clave viaje cifrada.")
        return 2
    if not args.folder.is_dir():
        print(f"No existe la carpeta {args.folder}")
        return 2

    state = args.folder / STATE_FILE
    try:
        sent = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
    except ValueError:
        print(f"La lista de enviados está dañada: borra {state} y vuelve a ejecutarlo.")
        return 2

    failed = False
    for path in sorted(args.folder.iterdir()):
        if path.suffix.lower() not in SUFFIXES or not path.is_file() or path.name.startswith(("~", ".")):
            continue
        if time.time() - path.stat().st_mtime < args.min_age:
            continue        # Puede que aún se esté escribiendo.
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        if digest in sent:
            continue
        code, detail = send(args.url, key, path.name, content)
        if code == 401:
            print(f"La clave no es válida: {detail}")
            return 2
        if code == 202:
            print(f"{path.name}: enviado. Revísalo y confírmalo en «Cargas».")
        elif code == 409:
            print(f"{path.name}: ya estaba importado.")
        else:
            print(f"{path.name}: no se ha enviado ({code or 'sin respuesta'}). {detail}")
            failed = True
            continue
        sent[digest] = path.name
        # Se apunta tras cada archivo: si algo falla después, este no se repite.
        temporary = state.with_name(state.name + ".tmp")
        temporary.write_text(json.dumps(sent, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temporary, state)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
