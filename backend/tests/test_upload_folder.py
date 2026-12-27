"""El script de ejemplo que sube los archivos nuevos de una carpeta (D93)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from scripts import upload_folder

KEY = "ifk_clave-de-prueba"


class Server:
    """Un servidor de mentira: responde lo que diga `answers` y apunta lo recibido."""

    def __init__(self) -> None:
        self.answers: list[tuple[int, dict]] = []
        self.received: list[tuple[str, str, bytes]] = []
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                server.received.append((self.path, self.headers["Authorization"], body))
                code, payload = server.answers.pop(0) if server.answers else (202, {"id": "1"})
                self.send_response(code)
                if code in (301, 302, 307):
                    self.send_header("Location", payload["to"])
                self.end_headers()
                self.wfile.write(json.dumps(payload).encode())

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/companies/c/imports"


@pytest.fixture
def server():
    server = Server()
    threading.Thread(target=server.http.serve_forever, daemon=True).start()
    yield server
    server.http.shutdown()
    server.http.server_close()


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("INSIGHTFLOW_API_KEY", KEY)
    (tmp_path / "ventas.csv").write_bytes(b"a;b\n1;2\n")
    (tmp_path / "notas.txt").write_text("no es de ventas")
    return tmp_path


def run(folder, server, *extra):
    return upload_folder.main([str(folder), "--url", server.url, "--min-age", "0", *extra])


def test_sends_each_new_file_once_with_the_key_in_the_header(folder, server):
    assert run(folder, server) == 0
    assert run(folder, server) == 0

    [(path, authorization, body)] = server.received
    assert path == "/companies/c/imports" and authorization == f"Bearer {KEY}"
    assert b'filename="ventas.csv"' in body and b"a;b\n1;2\n" in body
    (folder / "ventas.csv").write_bytes(b"a;b\n3;4\n")        # Cambiado: es otro archivo.
    assert run(folder, server) == 0
    assert len(server.received) == 2


def test_an_already_imported_file_is_not_sent_again(folder, server):
    server.answers = [(409, {"detail": "ya importado", "previous_batch_id": "x"})]

    assert run(folder, server) == 0
    assert run(folder, server) == 0
    assert len(server.received) == 1


@pytest.mark.parametrize("code", [429, 422, 500])
def test_a_file_that_was_not_accepted_is_tried_again(folder, server, code):
    server.answers = [(code, {"detail": "ahora no"})]

    assert run(folder, server) == 1
    assert run(folder, server) == 0
    assert len(server.received) == 2


def test_a_bad_key_stops_everything(folder, server, capsys):
    (folder / "otras.csv").write_bytes(b"x")
    server.answers = [(401, {"detail": "La clave no es válida."})]

    assert run(folder, server) == 2
    assert len(server.received) == 1
    assert KEY not in capsys.readouterr().out


def test_a_redirect_is_not_followed_so_the_key_does_not_travel(folder, server):
    server.answers = [(307, {"to": server.url + "/otro"})]

    assert run(folder, server) == 1
    assert len(server.received) == 1


@pytest.mark.parametrize("url", ["http://example.com/companies/c/imports", "file:///etc/passwd"])
def test_the_key_never_travels_without_https(folder, url):
    assert upload_folder.main([str(folder), "--url", url]) == 2


def test_without_the_environment_variable_nothing_is_sent(folder, server, monkeypatch):
    monkeypatch.delenv("INSIGHTFLOW_API_KEY")

    assert run(folder, server) == 2
    assert server.received == []


def test_a_file_still_being_written_waits(folder, server):
    assert upload_folder.main([str(folder), "--url", server.url]) == 0      # Recién creado.
    assert server.received == []
