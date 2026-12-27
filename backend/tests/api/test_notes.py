"""Notas en los gráficos (D104)."""

import pytest
from sqlalchemy import select

from app.models import ChartNote, Role

pytestmark = pytest.mark.db

NOTE = {"date_from": "2026-03-10", "date_to": "2026-03-12", "text": "  Obras en la calle  "}


@pytest.fixture
def member(db, dev_user, make_company, join):
    def enter(role=Role.OWNER):
        company = make_company()
        join(dev_user, company, role)
        db.commit()
        return company
    return enter


def url(company, note_id=None):
    return f"/companies/{company.id}/notes" + (f"/{note_id}" if note_id else "")


def foreign_note(db, company, make_user, join):
    user = make_user("otra@example.com")
    join(user, company, Role.ANALYST)
    note = ChartNote(company_id=company.id, author_id=user.id, date_from="2026-03-01",
                     date_to="2026-03-01", text="De otra")
    db.add(note)
    db.commit()
    return user, note


@pytest.mark.parametrize("role", [Role.OWNER, Role.ADMIN, Role.ANALYST])
def test_owners_admins_and_analysts_write_notes(client, member, role):
    company = member(role)

    created = client.post(url(company), json=NOTE)

    assert created.status_code == 201, created.text
    assert created.json() | {"id": None} == {
        "id": None, "date_from": "2026-03-10", "date_to": "2026-03-12", "text": "Obras en la calle",
        "author_name": "Usuario de desarrollo", "can_edit": True}


def test_a_reader_sees_the_notes_and_cannot_write(client, db, member, make_user, join):
    company = member(Role.READER)
    _, note = foreign_note(db, company, make_user, join)

    assert [(n["text"], n["can_edit"]) for n in client.get(url(company)).json()] == [("De otra", False)]
    assert client.post(url(company), json=NOTE).status_code == 403
    assert client.delete(url(company, note.id)).status_code == 403


def test_an_analyst_changes_only_its_own(client, db, member, make_user, join):
    company = member(Role.ANALYST)
    _, note = foreign_note(db, company, make_user, join)
    mine = client.post(url(company), json=NOTE).json()

    assert client.put(url(company, note.id), json=NOTE).status_code == 403
    changed = client.put(url(company, mine["id"]), json=NOTE | {"text": "Campaña"})
    assert changed.json()["text"] == "Campaña"
    assert client.delete(url(company, mine["id"])).status_code == 204


def test_an_owner_changes_all_of_them(client, db, member, make_user, join):
    company = member(Role.OWNER)
    _, note = foreign_note(db, company, make_user, join)

    assert client.put(url(company, note.id), json=NOTE).status_code == 200
    assert client.delete(url(company, note.id)).status_code == 204


@pytest.mark.parametrize("change", [
    {"text": "x" * 151}, {"text": "   "}, {"date_to": "2026-03-09"}, {"date_from": "ayer"},
])
def test_a_note_that_is_not_valid_is_rejected(client, member, change):
    company = member()
    assert client.post(url(company), json=NOTE | change).status_code == 422


def test_only_the_notes_that_touch_the_period_are_listed(client, member):
    company = member()
    for first, last in (("2026-02-01", "2026-02-28"), ("2026-02-20", "2026-03-01"),
                        ("2026-03-31", "2026-04-02"), ("2026-04-01", "2026-04-01")):
        client.post(url(company), json={"date_from": first, "date_to": last, "text": first})

    listed = client.get(url(company), params={"date_from": "2026-03-01", "date_to": "2026-03-31"}).json()

    assert [n["text"] for n in listed] == ["2026-02-20", "2026-03-31"]


def test_the_note_stays_without_a_name_when_its_author_is_deleted(client, db, member, make_user, join):
    company = member()
    user, _ = foreign_note(db, company, make_user, join)

    db.delete(user)
    db.commit()

    assert [(n["text"], n["author_name"]) for n in client.get(url(company)).json()] == [("De otra", None)]
    assert db.scalar(select(ChartNote.author_id)) is None
