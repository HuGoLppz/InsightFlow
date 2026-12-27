"""El idioma de cada persona en la API (mejora 24, D119)."""

import csv
import io
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import delete, select

from app import i18n
from app.i18n import msg, msg_n
from app.models import AnalysisResult, BatchStatus, ImportIssue, PasswordReset
from app.services import auth, export, saved_results
from app.services.access import require_access
from app.services.imports.issues import Issue, Level
from app.services.imports.persistence import insert_issues
from app.services.imports.queue import _fail

from tests.api.test_shared_account import demo, visitor  # noqa: F401 (son fixtures)

pytestmark = pytest.mark.db

PERIOD = {"date_from": "2026-11-01", "date_to": "2026-11-30"}


@pytest.fixture
def company(db, dev_user, make_company, join):
    company = make_company()
    join(dev_user, company)
    db.commit()
    return company


def _in(language: str) -> dict[str, str]:
    return {"Accept-Language": language}


# --- Qué idioma ---

def test_without_a_session_the_browser_decides(client):
    said = {language: client.get("/auth/me", headers=_in(language)).json()["detail"]
            for language in ("es-ES", "en-US,en;q=0.9", "fr-CA", "de")}
    assert said == {"es-ES": "Inicia sesión para continuar.",
                    "en-US,en;q=0.9": "Sign in to continue.",
                    "fr-CA": "Connectez-vous pour continuer.",
                    "de": "Inicia sesión para continuar."}
    assert client.get("/auth/me").json()["detail"] == "Inicia sesión para continuar."


def test_what_the_person_chose_wins_over_the_browser(client, dev_user, company):
    assert client.get("/auth/me").json()["language"] is None
    assert client.put("/auth/language", json={"language": "fr"}).status_code == 204
    assert client.get("/auth/me").json()["language"] == "fr"

    other = "/companies/00000000-0000-0000-0000-000000000000"
    assert client.get(other, headers=_in("en")).json()["detail"] == "Entreprise introuvable"
    definitions = client.get(f"/companies/{company.id}/indicators", params=PERIOD,
                             headers=_in("en")).json()["definitions"]
    assert definitions["average_order_value"] == "Ventes nettes divisées par le nombre de commandes."


def test_only_the_three_languages_can_be_chosen(client, dev_user):
    response = client.put("/auth/language", json={"language": "de"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == (
        "Idioma: tiene que ser uno de estos valores: 'es', 'en' o 'fr'.")


def test_validation_messages_follow_the_language(client, dev_user):
    response = client.put("/auth/language", json={}, headers=_in("en"))
    assert response.json()["detail"][0]["msg"] == "“Language” is missing."


def test_the_shared_account_uses_the_language_of_each_browser(visitor, demo):  # noqa: F811
    assert visitor.get("/auth/me").json()["language"] is None
    response = visitor.patch(f"/companies/{demo.id}", json={"name": "Otra"}, headers=_in("en"))
    assert response.json()["detail"] == "This is the shared demo account: it is view-only."


# --- Los correos: en el idioma de quien los recibe ---

def test_the_reset_mail_goes_in_the_language_of_the_account(client, db, outbox):
    ana = auth.create_user(db, email="ana@tienda.example", display_name="Ana", password="una-clave-larga")
    db.commit()
    client.post("/auth/password/forgot", json={"email": ana.email}, headers=_in("en"))
    assert outbox[-1].subject == "Choose a new password for InsightFlow"     # Aún no ha elegido.

    ana.language = "fr"
    db.execute(delete(PasswordReset))        # Para no esperar entre dos peticiones.
    db.commit()
    client.post("/auth/password/forgot", json={"email": ana.email}, headers=_in("en"))
    assert outbox[-1].subject == "Choisissez un nouveau mot de passe pour InsightFlow"
    assert outbox[-1].text.startswith("Bonjour,") and "/restablecer#" in outbox[-1].text


def test_an_invitation_goes_in_the_language_of_the_guest_or_of_the_host(client, db, company, outbox):
    auth.create_user(db, email="luc@tienda.example", display_name="Luc",
                     password="una-clave-larga").language = "fr"
    db.commit()
    for email in ("luc@tienda.example", "sin-cuenta@tienda.example"):
        response = client.post(f"/companies/{company.id}/invitations",
                               json={"email": email, "role": "reader"}, headers=_in("en"))
        assert response.status_code == 201, response.text
    assert [mail.subject for mail in outbox] == ["Invitation à Empresa A sur InsightFlow",
                                                 "Invitation to Empresa A on InsightFlow"]
    assert "avec le rôle Lecteur" in outbox[0].text and "with the role Viewer" in outbox[1].text


# --- Lo que se guarda ---

def test_a_saved_result_is_never_given_in_another_language(db, dev_user, company):
    access = require_access(db, user_id=dev_user.id, company_id=company.id)

    def ask(language):
        with i18n.use(language):
            return saved_results.get(db, access, "algo", lambda: i18n._("Ventas netas"))

    assert [ask("es"), ask("en"), ask("fr")] == ["Ventas netas", "Net sales", "Ventes nettes"]
    assert [ask("es"), ask("en"), ask("fr")] == ["Ventas netas", "Net sales", "Ventes nettes"]
    assert len(db.scalars(select(AnalysisResult.key)).all()) == 3


def test_issues_and_failures_are_read_in_the_language_of_the_reader(client, db, company, make_batch,
                                                                    monkeypatch):
    words = {"falta «{field}»": "“{field}” is missing",
             "{n} filas vacías": {"one": "{n} empty row", "other": "{n} empty rows"}}
    real = i18n.catalog
    monkeypatch.setattr(i18n, "catalog", lambda language: words if language == "en" else real(language))
    batch = make_batch(company)
    insert_issues(db, company.id, batch.id, [
        Issue(Level.ERROR, "missing", msg("falta «{field}»", field="importe"), row=2),
        Issue(Level.INFO, "empty", msg_n("{n} fila vacía", "{n} filas vacías", 1200)),
        Issue(Level.INFO, "old", "de antes, sin traducción")])
    _fail(batch, msg("falta «{field}»", field="Fecha"))
    db.commit()

    # En la base, siempre en español: es lo que leen los registros y las consultas a mano.
    assert set(db.scalars(select(ImportIssue.message))) == {
        "falta «importe»", "1.200 filas vacías", "de antes, sin traducción"}
    assert (batch.status, batch.failure_reason) == (BatchStatus.FAILED, "falta «Fecha»")

    url = f"/companies/{company.id}/imports/{batch.id}"
    for language, said, failure in (
            ("es", {"falta «importe»", "1.200 filas vacías", "de antes, sin traducción"}, "falta «Fecha»"),
            ("en", {"“importe” is missing", "1,200 empty rows", "de antes, sin traducción"},
             "“Fecha” is missing")):
        issues = client.get(f"{url}/issues", headers=_in(language)).json()["items"]
        assert {issue["message"] for issue in issues} == said
        assert client.get(url, headers=_in(language)).json()["failure_reason"] == failure
        listed = client.get(f"/companies/{company.id}/imports", headers=_in(language)).json()["items"]
        assert listed[0]["failure_reason"] == failure


# --- Las cifras y las descargas ---

def test_the_figures_do_not_change_with_the_language(client, db, company, make_batch, make_line):
    batch = make_batch(company)
    batch.status, batch.confirmed_at = BatchStatus.CONFIRMED, datetime.now(timezone.utc)
    for row, amount in enumerate(("1234.50", "-20.25", "10"), start=2):
        make_line(batch, row=row, transaction_date=datetime(2026, 11, row, 12, tzinfo=timezone.utc),
                  amount=Decimal(amount), currency="EUR", document_id=f"D-{row}", quantity=Decimal(1))
    db.commit()
    url = f"/companies/{company.id}/indicators"
    answers = [client.get(url, params=PERIOD, headers=_in(language)).json()
               for language in ("es", "en", "fr")]
    assert answers[0]["current"]["by_currency"][0]["net_sales"]["value"] == "1224.2500"
    assert answers[0]["current"] == answers[1]["current"] == answers[2]["current"]
    assert len({answer["definitions"]["net_sales"] for answer in answers}) == 3


def test_a_csv_opens_in_the_excel_of_each_language():
    columns = [export.Column("Producto", export.Kind.TEXT), export.Column("Importe", export.Kind.AMOUNT)]
    texts = {}
    for language, delimiter in (("es", ";"), ("en", ","), ("fr", ";")):
        with i18n.use(language):
            texts[language] = export.csv_text([["Taza, azul", Decimal("1234.50")]], columns)
        [row] = csv.reader(io.StringIO(texts[language]), delimiter=delimiter)
        assert row == ["Taza, azul", "1234.50" if language == "en" else "1234,50"]
    assert texts["es"] == texts["fr"]
