"""Registro abierto con 30 días de prueba (D94)."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.models import Company, CompanyMembership, Role, Signup, User
from app.services import auth, companies, invitations, signup, trial
from app.services.access import AccessDenied, Permission, require_access
from app.services.errors import Conflict
from app.services.user_admin import UserAdminError, run

pytestmark = pytest.mark.db

T0 = datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)
DAY = timedelta(days=1)
EMAIL, PASSWORD = "ana@tienda.example", "secreta-de-ana"


def ask(db, *, email=EMAIL, password=PASSWORD, name="Ana", now=T0):
    return signup.request(db, email=email, display_name=name, password=password, now=now)


def sign_up(db, *, email=EMAIL, now=T0) -> User:
    return signup.confirm(db, ask(db, email=email, now=now).token, password=PASSWORD, now=now).user


@pytest.fixture
def join_role(db):
    def _join(user, company, role):
        db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=role))
        db.flush()
    return _join


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


# --- Crear la cuenta -----------------------------------------------------------------

def test_there_is_no_account_until_the_link_is_used(db):
    asked = ask(db, email=" Ana@Tienda.example ")
    assert count(db, User) == 0
    with pytest.raises(auth.LoginFailed):
        auth.login(db, email=EMAIL, password=PASSWORD, now=T0)

    result = signup.confirm(db, asked.token, password=PASSWORD, now=T0 + DAY)

    assert (result.user.email, result.user.display_name) == (EMAIL, "Ana")
    assert auth.resolve(db, result.token, now=T0 + DAY) == result.user
    assert result.user.trial_ends_at == T0 + 31 * DAY        # 30 días desde que se confirma.
    with pytest.raises(signup.SignupLinkInvalid):            # El enlace vale una vez.
        signup.confirm(db, asked.token, password=PASSWORD, now=T0 + DAY)


def test_only_hashes_are_stored(db):
    asked = ask(db)
    stored = db.scalar(select(Signup))
    assert stored.token_hash == auth.digest(asked.token)
    assert stored.password_hash.startswith("$argon2id$")


def test_whoever_opens_the_link_has_to_know_the_password_that_was_chosen(db):
    """Alguien pone el correo de Ana y una contraseña suya. Si a Ana le bastara con pulsar el
    enlace, tendría una cuenta de la que otro sabe la contraseña."""
    asked = ask(db, password="la-del-atacante")
    with pytest.raises(auth.LoginFailed, match="al crear la cuenta"):
        signup.confirm(db, asked.token, password="la-que-prueba-ana", now=T0)
    assert count(db, User) == 0


def test_the_link_expires_after_three_days_and_the_sweep_forgets_it(db):
    asked = ask(db)
    signup.purge_expired(db, now=T0 + 3 * DAY - timedelta(seconds=1))
    assert count(db, Signup) == 1
    with pytest.raises(signup.SignupLinkInvalid):
        signup.confirm(db, asked.token, password=PASSWORD, now=T0 + 3 * DAY)
    assert signup.purge_expired(db, now=T0 + 3 * DAY) == 1
    assert count(db, Signup) == 0


def test_asking_again_waits_two_minutes_and_then_replaces_the_link(db):
    first = ask(db)
    assert ask(db, now=T0 + timedelta(seconds=119)) is None
    second = ask(db, now=T0 + timedelta(minutes=2))
    with pytest.raises(signup.SignupLinkInvalid):
        signup.confirm(db, first.token, password=PASSWORD, now=T0 + timedelta(minutes=3))
    assert signup.confirm(db, second.token, password=PASSWORD, now=T0 + timedelta(minutes=3)).token


def test_an_email_with_an_account_gets_no_link_and_nothing_changes(db):
    ana = auth.create_user(db, email=EMAIL, display_name="Ana", password=PASSWORD)

    asked = ask(db, password="otra-contraseña")

    assert asked == signup.Requested(token=None)
    assert ask(db, now=T0 + timedelta(minutes=1)) is None        # Tampoco le llena el buzón.
    assert ana.trial_ends_at is None
    assert auth.login(db, email=EMAIL, password=PASSWORD, now=T0).user == ana


def test_an_account_created_meanwhile_is_not_touched(db):
    asked = ask(db)
    auth.create_user(db, email=EMAIL, display_name="Ana", password="la-del-script-1")
    with pytest.raises(Conflict, match="ya hay una cuenta"):
        signup.confirm(db, asked.token, password=PASSWORD, now=T0)
    assert auth.login(db, email=EMAIL, password="la-del-script-1", now=T0).token


# --- La prueba -------------------------------------------------------------------------

@pytest.mark.parametrize(("when", "left"), [
    (T0, 30), (T0 + timedelta(seconds=1), 30), (T0 + DAY, 29), (T0 + 29 * DAY, 1),
    (T0 + 30 * DAY - timedelta(seconds=1), 1), (T0 + 30 * DAY, 0), (T0 + 90 * DAY, 0)])
def test_the_days_left(when, left):
    assert trial.of(T0 + 30 * DAY, now=when) == trial.Trial(ends_at=T0 + 30 * DAY, days_left=left)
    assert trial.has_ended(T0 + 30 * DAY, now=when) is (left == 0)


def test_without_a_date_there_is_no_trial_and_it_never_ends():
    assert trial.of(None) is None
    assert trial.has_ended(None) is False


def company_of(db, user, name="Tienda", now=T0) -> Company:
    return db.get(Company, companies.create_company(db, user_id=user.id, name=name, now=now).id)


def test_every_company_of_the_account_ends_the_same_day(db):
    ana = sign_up(db)
    first = company_of(db, ana)
    last = company_of(db, ana, "Otra", now=T0 + 29 * DAY)      # Crear otra no empieza de cero.
    assert first.trial_ends_at == last.trial_ends_at == ana.trial_ends_at == T0 + 30 * DAY


def test_when_it_ends_the_account_cannot_create_companies(db):
    ana = sign_up(db)
    with pytest.raises(AccessDenied, match="ha terminado"):
        company_of(db, ana, now=T0 + 30 * DAY)
    assert count(db, Company) == 0


ENDED = {
    # Ver y descargar, según su papel. El propietario conserva lo que protege los datos:
    # quitar a alguien y borrar la empresa.
    Role.OWNER: {Permission.VIEW, Permission.EXPORT, Permission.MANAGE_MEMBERS, Permission.DELETE_COMPANY,
                 Permission.DOWNLOAD_ALL, Permission.EXPORT_CONTACTS,
                 Permission.VIEW_ACTIVITY,
                 Permission.MANAGE_ASSISTANTS},     # D109: para anular claves; crear, no.
    Role.ADMIN: {Permission.VIEW, Permission.EXPORT, Permission.EXPORT_CONTACTS, Permission.VIEW_ACTIVITY},
    Role.ANALYST: {Permission.VIEW, Permission.EXPORT},
    Role.READER: {Permission.VIEW},
}


@pytest.mark.parametrize("role", list(Role))
def test_when_it_ends_everyone_in_the_company_can_only_look(db, make_user, join_role, role):
    company = company_of(db, sign_up(db))
    company.analysts_can_import = True
    guest = make_user("invitada@example.com")       # Su cuenta no está en prueba: da igual.
    join_role(guest, company, role)

    before = require_access(db, user_id=guest.id, company_id=company.id, now=T0 + 30 * DAY - timedelta(seconds=1))
    after = require_access(db, user_id=guest.id, company_id=company.id, now=T0 + 30 * DAY)

    assert (Permission.IMPORT in before.permissions) is (role is not Role.READER)
    assert after.permissions == ENDED[role]
    listed = companies.list_user_companies(db, user_id=guest.id, now=T0 + 30 * DAY)
    assert [set(c.permissions) for c in listed] == [ENDED[role]]


def test_the_refusal_explains_that_the_trial_is_over(db):
    ana = sign_up(db)
    company = company_of(db, ana)
    ended = require_access(db, user_id=ana.id, company_id=company.id, now=T0 + 30 * DAY)
    with pytest.raises(AccessDenied, match="periodo de prueba.*importar archivos"):
        ended.require(Permission.IMPORT)
    with pytest.raises(AccessDenied, match="periodo de prueba.*invitar"):
        invitations.create_invitation(db, access=ended, email="b@x.example", role=Role.OWNER, now=T0)


def test_whoever_is_on_trial_is_not_limited_in_a_company_that_is_not(db, make_company, join_role):
    ana, company = sign_up(db), make_company("La de siempre")
    join_role(ana, company, Role.ADMIN)
    access = require_access(db, user_id=ana.id, company_id=company.id, now=T0 + 60 * DAY)
    assert Permission.IMPORT in access.permissions


def test_an_account_born_from_an_invitation_shares_the_trial_of_that_company(db, make_company, access_to):
    """Si no, bastaría con invitarse a uno mismo con otro correo para no caducar nunca."""
    ana = sign_up(db)
    company = company_of(db, ana)
    owner = require_access(db, user_id=ana.id, company_id=company.id, now=T0)
    on_trial = invitations.create_invitation(db, access=owner, email="ana+2@tienda.example",
                                             role=Role.OWNER, now=T0).token
    always = invitations.create_invitation(db, access=access_to(make_company("La de siempre")),
                                           email="luis@tienda.example", role=Role.READER, now=T0).token

    def register(token):
        return invitations.register(db, token, display_name="X", password=PASSWORD, now=T0 + DAY).user

    assert register(on_trial).trial_ends_at == T0 + 30 * DAY
    assert register(always).trial_ends_at is None


# --- El script ---------------------------------------------------------------------------

def test_the_script_extends_the_account_and_its_companies(db, make_company, join_role):
    ana = sign_up(db, now=datetime.now(timezone.utc) - 10 * DAY)
    ends_at = ana.trial_ends_at
    mine, always = company_of(db, ana), make_company("La de siempre")
    someone_elses = make_company("De otra persona en prueba")
    someone_elses.trial_ends_at = T0
    join_role(ana, always, Role.OWNER)
    join_role(ana, someone_elses, Role.ADMIN)

    message = run(["ampliar", "ANA@tienda.example", "15"], db, None)

    assert EMAIL in message
    db.expire_all()
    assert ana.trial_ends_at == mine.trial_ends_at == ends_at + 15 * DAY
    assert always.trial_ends_at is None             # A la que no caduca no se le pone fecha.
    assert someone_elses.trial_ends_at == T0        # Ni se toca la de otra cuenta.


def test_a_trial_already_over_is_extended_from_today(db):
    now = datetime.now(timezone.utc)
    ana = sign_up(db, now=now - 100 * DAY)
    run(["ampliar", EMAIL, "10"], db, None)
    assert timedelta(0) <= ana.trial_ends_at - (now + 10 * DAY) < timedelta(minutes=1)


def test_the_script_can_remove_the_limit(db):
    ana = sign_up(db)
    company = company_of(db, ana)
    assert "sin límite" in run(["ampliar", EMAIL, "--sin-limite"], db, None)
    db.expire_all()
    assert (ana.trial_ends_at, company.trial_ends_at) == (None, None)


@pytest.mark.parametrize(("argv", "error"), [
    (["ampliar", EMAIL], "cuántos días"),
    (["ampliar", EMAIL, "10", "--sin-limite"], "una de las dos"),
    (["ampliar", EMAIL, "0"], "entre 1 y 3650"),
    (["ampliar", EMAIL, "99999999"], "entre 1 y 3650"),
    (["ampliar", "nadie@x.example", "10"], "No existe ningún usuario"),
    (["ampliar", "siempre@tienda.example", "10"], "no está en prueba"),
])
def test_mistakes_with_the_script_change_nothing(db, argv, error):
    ana = sign_up(db)
    auth.create_user(db, email="siempre@tienda.example", display_name="S", password=PASSWORD)
    with pytest.raises(UserAdminError, match=error):
        run(argv, db, None)
    assert ana.trial_ends_at == T0 + 30 * DAY
