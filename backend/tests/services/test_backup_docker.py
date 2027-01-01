"""La copia programada abre Docker si está cerrado (D149)."""

from types import SimpleNamespace

import pytest

from app.services.backup import BackupError, ensure_database

DOCKER = SimpleNamespace(pg_tools="docker")


class Machine:
    """Un equipo donde Docker tarda `after` intentos en responder, o no responde nunca (None)."""
    def __init__(self, after, database=True):
        self.after, self.database, self.calls, self.waited = after, database, [], 0

    def run(self, command, **_):
        what = command[1]
        self.calls.append(what)
        if what == "info":
            ok = self.after is not None and self.calls.count("info") > self.after
        else:
            ok = what != "compose" or self.database
        return SimpleNamespace(returncode=0 if ok else 1)

    def sleep(self, seconds):
        self.waited += seconds


def _ensure(machine, settings=DOCKER):
    ensure_database(settings, wait_s=60, run=machine.run, sleep=machine.sleep)


def test_with_docker_open_it_only_checks_the_database():
    machine = Machine(after=0)
    _ensure(machine)
    assert machine.calls == ["info", "compose"] and machine.waited == 0


def test_it_opens_docker_and_waits():
    machine = Machine(after=3)
    _ensure(machine)
    assert machine.calls == ["info", "desktop", "info", "info", "info", "compose"] and machine.waited == 10


def test_it_says_so_if_it_cannot():
    with pytest.raises(BackupError, match="no se ha podido abrir"):
        _ensure(Machine(after=None))
    with pytest.raises(BackupError, match="no arranca"):
        _ensure(Machine(after=0, database=False))


def test_without_docker_it_does_nothing():
    machine = Machine(after=None)
    _ensure(machine, SimpleNamespace(pg_tools="local"))
    assert machine.calls == []
