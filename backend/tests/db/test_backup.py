"""Copias de seguridad (D65): crear, caducar y, sobre todo, poder restaurar."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.db.engine import create_db_engine
from app.db.migrations import upgrade
from app.services import backup
from app.services.storage import LocalStorage

NOW = datetime(2026, 12, 23, 3, 15, tzinfo=UTC)     # Un miércoles.


# --- Qué copias se conservan --------------------------------------------------------

def test_a_daily_schedule_keeps_seven_days_and_four_weeks():
    moments = [NOW - timedelta(days=n) for n in range(60)]
    kept = sorted((m.date().isoformat() for m in backup.to_keep(moments, NOW)), reverse=True)
    assert kept == ["2026-12-23", "2026-12-22", "2026-12-21", "2026-12-20", "2026-12-19", "2026-12-18",
                    "2026-12-17",
                    "2026-12-13", "2026-12-06"]       # Los domingos de las semanas anteriores.


def test_only_the_last_copy_of_a_day_is_kept():
    earlier = NOW - timedelta(hours=2)
    assert backup.to_keep([earlier, NOW], NOW) == {NOW}


def test_old_copies_expire_even_if_there_are_few_but_never_the_newest():
    old, older = NOW - timedelta(days=90), NOW - timedelta(days=91)
    assert backup.to_keep([older, old, NOW], NOW) == {NOW}
    assert backup.to_keep([older, old], NOW) == {old}
    assert backup.to_keep([], NOW) == set()


# --- Crear y caducar, sin PostgreSQL -------------------------------------------------

def key(name="original.csv"):
    return f"{uuid.uuid4()}/{uuid.uuid4()}/{name}"


@pytest.fixture
def settings(tmp_path):
    return get_settings().model_copy(update={"backup_dir": tmp_path / "copias"})


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(tmp_path / "storage")


@pytest.fixture
def add(storage, tmp_path):
    def save(name, content=b"fecha;importe\n"):
        source = tmp_path / "origen"
        source.write_bytes(content)
        storage.save(name, source)
        return name
    return save


@pytest.fixture
def fake_dump(monkeypatch):
    monkeypatch.setattr(backup, "_run", lambda command, env, *, stdout, **_: stdout.write(b"volcado"))


def test_a_deleted_original_disappears_when_its_last_copy_expires(settings, storage, add, fake_dump):
    root = settings.backup_dir
    gone, stays = add(key()), add(key())
    add("e2e/lo-que-sea.csv")                        # No es de una carga.
    first = backup.create(settings, storage, now=NOW - timedelta(days=60))
    assert set(first.files) == {gone, stays}
    storage.delete_prefix(gone.rsplit("/", 1)[0])
    backup.create(settings, storage, now=NOW)

    assert (root / "originales" / gone).is_file()     # Aún la nombra la primera.
    assert backup.prune(root, now=NOW) == [first.name]
    assert not (root / "originales" / gone.split("/")[0]).exists()
    assert (root / "originales" / stays).is_file()


def test_a_failed_copy_leaves_nothing_behind(settings, storage, monkeypatch):
    def fail(*args, **kwargs):
        raise backup.BackupError("no responde")
    monkeypatch.setattr(backup, "_run", fail)
    with pytest.raises(backup.BackupError):
        backup.create(settings, storage, now=NOW)
    assert list(settings.backup_dir.iterdir()) == []


def test_a_damaged_original_is_detected(settings, storage, add, fake_dump):
    name = add(key())
    made = backup.create(settings, storage, now=NOW)
    backup.verify(settings.backup_dir, made)
    (settings.backup_dir / "originales" / name).write_bytes(b"otra cosa")
    with pytest.raises(backup.BackupError, match="dañado"):
        backup.verify(settings.backup_dir, made)


def test_an_unreadable_copy_stops_the_cleanup(settings, storage, add, fake_dump):
    add(key())
    made = backup.create(settings, storage, now=NOW - timedelta(days=60))
    (made.path / "manifest.json").write_text("{", encoding="utf-8")
    with pytest.raises(backup.BackupError, match="no se puede leer"):
        backup.prune(settings.backup_dir, now=NOW)


def test_the_password_is_never_in_the_arguments(settings):
    local = settings.model_copy(update={"pg_tools": "local"})
    command, env = backup._command(local, "pg_dump", local.database_url)
    secret = local.postgres_password.get_secret_value()
    assert not any(secret in argument for argument in command)
    assert env["PGPASSWORD"] == secret


# --- De verdad: volcar una base de datos y restaurarla en otra -----------------------

@pytest.fixture
def databases():
    """Dos nombres de base de datos propios de este test, que se borran al terminar."""
    url = get_settings().test_database_url
    names = [f"insightflow_test_copia_{uuid.uuid4().hex[:8]}" for _ in range(2)]
    admin = create_db_engine(url.set(database="postgres"))
    with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text(f"CREATE DATABASE {names[0]}"))
        yield url, names
        for name in names:
            conn.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
    admin.dispose()


@pytest.mark.db
def test_a_copy_can_be_restored_in_an_empty_database(settings, storage, add, databases, tmp_path):
    url, (source, target) = databases
    company = str(uuid.uuid4())
    engine = create_db_engine(url.set(database=source))
    with engine.begin() as conn:
        upgrade(conn)
        conn.execute(text("INSERT INTO companies (id, name, timezone) VALUES (:id, 'Peñón ✓', 'UTC')"),
                     {"id": company})
    engine.dispose()
    name = add(f"{company}/{uuid.uuid4()}/original.csv", b"contenido")

    made = backup.create(settings, storage, now=NOW, database=url.set(database=source))
    restored_files = LocalStorage(tmp_path / "restaurado")
    copied = backup.restore(settings, backup.find(settings.backup_dir, made.name),
                            database=target, storage=restored_files)

    assert copied == 1
    with restored_files.local_copy(name) as path:
        assert path.read_bytes() == b"contenido"
    engine = create_db_engine(url.set(database=target))
    with engine.begin() as conn:
        assert conn.scalar(text("SELECT name FROM companies")) == "Peñón ✓"
        assert conn.scalar(text("SELECT count(*) FROM alembic_version")) == 1
        # El aislamiento por empresa también se restaura: sin empresa elegida no se ve ninguna.
        conn.execute(text("SET LOCAL ROLE insightflow_app"))
        assert conn.scalar(text("SELECT count(*) FROM companies")) == 0
    engine.dispose()

    # Nunca encima de una base de datos con tablas.
    with pytest.raises(backup.BackupError, match="no está vacía"):
        backup.restore(settings, made, database=target, storage=restored_files)
