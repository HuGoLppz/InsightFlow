"""Paginación por cursor del historial de cargas y de las incidencias (etapa E, tarea E7).

Con `offset`, PostgreSQL tiene que recorrer y descartar todas las filas
anteriores: la página 600 de 6.668 incidencias es mucho más lenta que la
primera. Con un cursor, cada página empieza justo después del último elemento de
la anterior, a la misma velocidad sea cual sea la página.
"""

import hashlib
import itertools

import pytest

from app.models import ImportBatch, ImportIssue
from app.services.imports.persistence import list_batches, page_batch_issues
from app.services.pagination import InvalidCursor, decode_cursor, encode_cursor

pytestmark = pytest.mark.db

_counter = itertools.count()


@pytest.fixture
def company_with_batches(db, access_to, make_company):
    def make(n: int):
        company = make_company()
        batches = []
        for _ in range(n):
            digest = hashlib.sha256(str(next(_counter)).encode()).hexdigest()
            batch = ImportBatch(company_id=company.id, profile_snapshot={"name": "Perfil"},
                                source_filename="ventas.csv", source_sha256=digest,
                                source_size_bytes=1)
            db.add(batch)
            db.flush()
            batches.append(batch)
        return access_to(company), batches
    return make


def all_pages(fetch, limit):
    """Recorre todas las páginas; devuelve los elementos y cuántas páginas hubo."""
    items, cursor, pages = [], None, 0
    while True:
        page = fetch(limit=limit, after=cursor)
        items += page.items
        pages += 1
        if page.next_cursor is None:
            return items, pages
        cursor = page.next_cursor


def test_the_history_is_walked_page_by_page_newest_first(db, company_with_batches):
    access, batches = company_with_batches(7)

    items, pages = all_pages(lambda **kw: list_batches(db, access=access, **kw), limit=3)

    assert [b.id for b in items] == [b.id for b in reversed(batches)]
    assert pages == 3


def test_the_last_full_page_has_no_next_cursor(db, company_with_batches):
    access, _ = company_with_batches(4)

    first = list_batches(db, access=access, limit=2)
    second = list_batches(db, access=access, limit=2, after=first.next_cursor)

    assert len(second.items) == 2
    assert second.next_cursor is None


def test_a_new_batch_does_not_shift_the_next_page(db, company_with_batches, access_to):
    access, batches = company_with_batches(4)
    first = list_batches(db, access=access, limit=2)

    newer = ImportBatch(company_id=access.company_id, profile_snapshot={"name": "Perfil"},
                        source_filename="nueva.csv", source_sha256="f" * 64, source_size_bytes=1)
    db.add(newer)
    db.flush()

    # Con offset, la página 2 repetiría una carga ya vista; con el cursor, no.
    second = list_batches(db, access=access, limit=2, after=first.next_cursor)
    assert [b.id for b in second.items] == [batches[1].id, batches[0].id]


def test_issues_are_walked_whole_batch_first_then_by_row(db, company_with_batches):
    access, (batch,) = company_with_batches(1)
    rows = [7, None, 3, 3, None, 12, 5]
    for n, row in enumerate(rows):
        db.add(ImportIssue(company_id=batch.company_id, import_batch_id=batch.id,
                           level="warning" if n % 2 else "error", code=f"c{n}",
                           message=f"incidencia {n}", source_row_number=row))
    db.flush()

    items, pages = all_pages(
        lambda **kw: page_batch_issues(db, access=access, batch_id=batch.id, **kw), limit=2)

    assert [i.row for i in items] == [None, None, 3, 3, 5, 7, 12]
    assert [i.code for i in items][:2] == ["c1", "c4"]          # Mismo orden que antes: por id.
    assert pages == 4
    errors, _ = all_pages(lambda **kw: page_batch_issues(
        db, access=access, batch_id=batch.id, level="error", **kw), limit=2)
    assert [i.code for i in errors] == ["c4", "c2", "c6", "c0"]     # Filas: sin fila, 3, 5, 7.


def test_the_cursor_roundtrips_and_is_opaque():
    cursor = encode_cursor("batches", ["2026-12-17T10:00:00+00:00", "abc"])
    assert "2026" not in cursor
    assert decode_cursor(cursor, "batches") == ["2026-12-17T10:00:00+00:00", "abc"]


@pytest.mark.parametrize("cursor", ["no-es-un-cursor", encode_cursor("issues", [1, 2])])
def test_a_broken_or_foreign_cursor_is_rejected(cursor):
    with pytest.raises(InvalidCursor):
        decode_cursor(cursor, "batches")


def test_a_cursor_with_wrong_values_is_rejected(db, company_with_batches):
    access, _ = company_with_batches(1)
    with pytest.raises(InvalidCursor):
        list_batches(db, access=access, after=encode_cursor("batches", ["ayer", "x"]))
