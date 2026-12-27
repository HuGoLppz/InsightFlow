"""Crear una cuenta desde la web y su prueba, por la API (D94)."""

import logging
import re
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import Company, CompanyMembership, Role, User
from app.services import auth

from .conftest import DEV_PASSWORD

pytestmark = pytest.mark.db

EMAIL, PASSWORD = "ana@tienda.example", "secreta-de-ana"
FORM = {"email": EMAIL, "display_name": "Ana", "password": PASSWORD}
CSV = b"Fecha,Total\n01/03/2026,10\n"


@pytest.fixture
def is_open(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "signup_enabled", True)


def token_in(mail) -> str:
    return re.search(r"/confirmar-cuenta#(\S+)", mail.text).group(1)


def test_it_is_closed_unless_it_is_turned_on(client, outbox):
    assert client.get("/auth/signup").json() == {"open": False}
    for path, body in (("/auth/signup", FORM), ("/auth/signup/confirm", {"token": "x", "password": "x"})):
        response = client.post(path, json=body)
        assert response.status_code == 403
        assert "no está abierto" in response.json()["detail"]
    assert outbox == []


def test_from_the_form_to_the_application(client, is_open, outbox):
    assert client.get("/auth/signup").json() == {"open": True}
    assert client.post("/auth/signup", json=FORM).status_code == 202
    [mail] = outbox
    assert mail.to == EMAIL

    response = client.post("/auth/signup/confirm", json={"token": token_in(mail), "password": PASSWORD})

    assert response.status_code == 201, response.text
    me = client.get("/auth/me").json()
    assert (me["email"], me["display_name"], me["trial"]["days_left"]) == (EMAIL, "Ana", 30)
    company = client.post("/companies", json={"name": "Tienda"}).json()
    assert company["trial"] == me["trial"]
    assert "import" in company["permissions"]


def test_the_answer_is_the_same_with_an_account_and_without_it(client, db, is_open, outbox):
    auth.create_user(db, email="bea@tienda.example", display_name="Bea", password=PASSWORD)
    known = client.post("/auth/signup", json=FORM | {"email": "bea@tienda.example"})
    unknown = client.post("/auth/signup", json=FORM)
    again = client.post("/auth/signup", json=FORM)
    assert {(r.status_code, r.content) for r in (known, unknown, again)} == {(202, b"")}

    to_bea, to_ana = outbox             # A quien ya tiene cuenta se le dice, solo a su correo.
    assert to_bea.to == "bea@tienda.example"
    assert "ya tienes una cuenta" in to_bea.text and "#" not in to_bea.text
    assert token_in(to_ana)


def test_the_mail_does_not_carry_what_the_stranger_wrote(client, is_open, outbox):
    # Cualquiera puede poner el correo de otra persona: su «nombre» sería un anuncio.
    client.post("/auth/signup", json=FORM | {"display_name": "Gana dinero en http://malo.example"})
    assert "malo.example" not in outbox[0].text + outbox[0].subject


def test_each_address_can_only_ask_so_many_times(client, is_open, outbox):
    client.app.state.signup_throttle.max_failures = 2
    answers = [client.post("/auth/signup", json=FORM | {"email": f"p{i}@x.example"}) for i in range(3)]
    assert [r.status_code for r in answers] == [202, 202, 429]
    assert "crear cuentas" in answers[2].json()["detail"] and int(answers[2].headers["retry-after"]) > 0
    assert len(outbox) == 2


@pytest.mark.parametrize(("change", "message"), [
    ({"password": "once-letras"}, "al menos 12 caracteres"),
    ({"password": "x" * 1025}, "como mucho 1024"),
    ({"email": "ana@tienda"}, "email válido"),
    ({"display_name": "x" * 201}, "como mucho 200"),
])
def test_the_form_is_checked(client, is_open, outbox, change, message):
    response = client.post("/auth/signup", json=FORM | change)
    assert response.status_code == 422
    assert message in response.json()["detail"][0]["msg"]
    assert outbox == []


def test_a_wrong_password_or_link_opens_nothing(client, db, is_open, outbox):
    client.post("/auth/signup", json=FORM)
    wrong = client.post("/auth/signup/confirm", json={"token": token_in(outbox[0]), "password": "no-es-esta"})
    assert wrong.status_code == 401 and "al crear la cuenta" in wrong.json()["detail"]
    assert client.post("/auth/signup/confirm",
                       json={"token": "inventado", "password": PASSWORD}).status_code == 404
    assert db.scalar(select(User)) is None


def test_a_failed_delivery_looks_the_same_and_is_logged_without_the_address(client, is_open, mailer, caplog):
    mailer.fail = True
    with caplog.at_level(logging.INFO):
        assert client.post("/auth/signup", json=FORM).status_code == 202
    ours = [r.getMessage() for r in caplog.records if r.name.startswith(("app", "insightflow"))]
    assert any("correo" in m for m in ours) and not any(EMAIL in m for m in ours)


def test_the_shared_account_gets_no_mail(client, is_open, outbox, monkeypatch):
    monkeypatch.setattr(get_settings(), "shared_account_email", EMAIL)      # D66
    assert client.post("/auth/signup", json=FORM).status_code == 202
    assert outbox == []


# --- Cuando acaba la prueba ----------------------------------------------------------------

@pytest.fixture
def ended(db, dev_user, make_company, join):
    company = make_company("Tienda")
    join(dev_user, company, Role.OWNER)
    dev_user.trial_ends_at = company.trial_ends_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()
    return company


def test_when_it_ends_it_can_be_read_but_not_changed(client, db, ended, outbox):
    url = f"/companies/{ended.id}"
    listed = client.get("/companies").json()[0]
    assert listed["trial"]["days_left"] == 0
    assert listed["permissions"] == ["delete_company", "download_all", "export", "export_contacts", "manage_assistants", "manage_members", "view", "view_activity"]
    assert client.get("/auth/me").json()["trial"]["days_left"] == 0
    assert client.get(f"{url}/imports").status_code == 200
    assert client.get(f"{url}/profiles").status_code == 200

    file = {"file": ("ventas.csv", CSV, "text/csv")}
    refused = [
        client.post("/companies", json={"name": "Otra"}),
        client.patch(url, json={"name": "Otro nombre"}),
        client.post(f"{url}/imports/inspect", files=file),
        client.post(f"{url}/invitations", json={"email": "x@x.example", "role": "reader"}),
    ]
    assert [r.status_code for r in refused] == [403] * 4
    for response in refused:
        assert "prueba" in response.json()["detail"]
    assert outbox == []


def test_when_it_ends_the_data_can_still_be_taken_away_and_deleted(client, db, ended):
    deleted = client.post(f"/companies/{ended.id}/deletion", json={"password": DEV_PASSWORD, "name": "Tienda"})
    assert deleted.status_code in (200, 201, 202), deleted.text
    assert client.post("/auth/account/delete", json={"password": DEV_PASSWORD}).status_code == 204


def test_a_batch_uploaded_in_time_cannot_be_confirmed_later(client, db, ended, make_batch):
    from app.models import BatchStatus
    batch = make_batch(ended)
    batch.status = BatchStatus.PENDING_REVIEW
    db.commit()
    response = client.post(f"/companies/{ended.id}/imports/{batch.id}/confirm")
    assert response.status_code == 403 and "prueba" in response.json()["detail"]


def test_the_accounts_and_companies_of_always_have_no_trial(client, dev_user):
    assert client.get("/auth/me").json()["trial"] is None
    assert client.post("/companies", json={"name": "Tienda"}).json()["trial"] is None


def test_on_trial_the_invitations_of_a_day_are_limited(client, db, dev_user, make_company, join, outbox):
    """Con el registro abierto, invitar es enviar correos a quien uno quiera."""
    always, on_trial = make_company("La de siempre"), make_company("En prueba")
    on_trial.trial_ends_at = datetime.now(timezone.utc) + timedelta(days=5)
    for company in (always, on_trial):
        join(dev_user, company, Role.OWNER)
    db.commit()

    def invite(company, i):
        return client.post(f"/companies/{company.id}/invitations",
                           json={"email": f"p{i}@x.example", "role": "reader"})

    assert {invite(on_trial, i).status_code for i in range(20)} == {201}
    refused = invite(on_trial, 20)
    assert refused.status_code == 429 and "20 invitaciones" in refused.json()["detail"]
    assert len(outbox) == 20
    assert {invite(always, i).status_code for i in range(21)} == {201}


def test_an_owner_can_still_remove_people_when_it_ends(client, db, ended, make_user, join):
    guest = make_user("ex-empleado@example.com")
    join(guest, ended, Role.READER)
    db.commit()
    assert client.delete(f"/companies/{ended.id}/members/{guest.id}").status_code == 204
    assert db.get(CompanyMembership, (ended.id, guest.id)) is None
    assert db.get(Company, ended.id).trial_ends_at is not None
