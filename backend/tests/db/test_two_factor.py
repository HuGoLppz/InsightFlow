"""Verificación en dos pasos: activarla, entrar con ella y quitarla (D95, T54)."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.models import LoginChallenge, RecoveryCode, Role, TwoFactor, User, UserSession
from app.services import auth, invitations, password_reset, totp, two_factor
from app.services.access import require_access
from app.services.errors import Conflict

pytestmark = pytest.mark.db

T0 = datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)
EMAIL, PASSWORD = "ana@tienda.example", "secreta-de-ana"
CIPHER = Fernet(Fernet.generate_key())


@pytest.fixture
def ana(db):
    return auth.create_user(db, email=EMAIL, display_name="Ana", password=PASSWORD)


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


class Phone:
    """La aplicación de códigos de Ana, y sus códigos de recuperación."""

    def __init__(self, db, user, *, now=T0) -> None:
        self.secret = two_factor.begin(db, user, password=PASSWORD, cipher=CIPHER, now=now).secret
        self.recovery = two_factor.enable(db, user, code=self.code(now), cipher=CIPHER, keep="", now=now)

    def code(self, now) -> str:
        return totp.code(self.secret, totp.step_at(now))


@pytest.fixture
def phone(db, ana) -> Phone:
    return Phone(db, ana)


def first_step(db, now) -> str:
    result = auth.login(db, email=EMAIL, password=PASSWORD, now=now)
    assert result.token is None         # Sin el segundo paso no hay sesión.
    return result.challenge


def finish(db, challenge, code, now, cipher=CIPHER):
    return two_factor.finish_login(db, challenge, code=code, cipher=cipher, now=now)


# --- Activarla ------------------------------------------------------------------

def test_it_is_off_until_a_first_code_proves_the_app_works(db, ana):
    setup = two_factor.begin(db, ana, password=PASSWORD, cipher=CIPHER, now=T0)
    assert not two_factor.status(db, ana).enabled
    assert auth.login(db, email=EMAIL, password=PASSWORD, now=T0).token

    with pytest.raises(two_factor.WrongCode):
        two_factor.enable(db, ana, code="000000", cipher=CIPHER, keep="", now=T0)
    assert not two_factor.status(db, ana).enabled

    codes = two_factor.enable(db, ana, code=totp.code(setup.secret, totp.step_at(T0)), cipher=CIPHER,
                              keep="", now=T0)
    assert two_factor.status(db, ana) == two_factor.Status(enabled=True, recovery_codes_left=10)
    assert len(set(codes)) == 10


def test_turning_it_on_asks_for_the_password_and_closes_the_other_sessions(db, ana):
    here = auth.login(db, email=EMAIL, password=PASSWORD, now=T0).token
    other = auth.login(db, email=EMAIL, password=PASSWORD, now=T0).token
    with pytest.raises(auth.WrongPassword):
        two_factor.begin(db, ana, password="no-es-la-suya", cipher=CIPHER, now=T0)
    assert count(db, TwoFactor) == 0

    setup = two_factor.begin(db, ana, password=PASSWORD, cipher=CIPHER, now=T0)
    two_factor.enable(db, ana, code=totp.code(setup.secret, totp.step_at(T0)), cipher=CIPHER,
                      keep=here, now=T0)

    assert auth.resolve(db, here, now=T0) is not None
    assert auth.resolve(db, other, now=T0) is None


def test_the_secret_and_the_recovery_codes_are_not_stored_in_the_clear(db, ana, phone):
    stored = db.scalar(select(TwoFactor.secret))
    assert totp.readable(phone.secret) not in stored
    assert CIPHER.decrypt(stored.encode()) == phone.secret
    hashes = set(db.scalars(select(RecoveryCode.code_hash)))
    assert hashes == {auth.digest(code.replace("-", "")) for code in phone.recovery}


def test_it_cannot_be_started_again_while_it_is_on(db, ana, phone):
    # Si se pudiera, empezar otra vez sin terminar la dejaría apagada.
    with pytest.raises(Conflict, match="ya está activada"):
        two_factor.begin(db, ana, password=PASSWORD, cipher=CIPHER, now=T0)
    with pytest.raises(Conflict):
        two_factor.enable(db, ana, code=phone.code(T0 + timedelta(minutes=1)), cipher=CIPHER, keep="",
                          now=T0 + timedelta(minutes=1))
    assert two_factor.status(db, ana).enabled


def test_an_activation_left_halfway_has_to_start_again(db, ana):
    setup = two_factor.begin(db, ana, password=PASSWORD, cipher=CIPHER, now=T0)
    late = T0 + timedelta(minutes=30)
    with pytest.raises(Conflict, match="vuelve a empezar"):
        two_factor.enable(db, ana, code=totp.code(setup.secret, totp.step_at(late)), cipher=CIPHER,
                          keep="", now=late)


def test_the_codes_of_the_activation_cannot_be_guessed(db, ana):
    setup = two_factor.begin(db, ana, password=PASSWORD, cipher=CIPHER, now=T0)
    for _ in range(5):
        with pytest.raises(two_factor.WrongCode):
            two_factor.enable(db, ana, code="000000", cipher=CIPHER, keep="", now=T0)
    with pytest.raises(two_factor.TooManyCodes):
        two_factor.enable(db, ana, code=totp.code(setup.secret, totp.step_at(T0)), cipher=CIPHER,
                          keep="", now=T0)


# --- Entrar -----------------------------------------------------------------------

def test_the_session_opens_only_after_the_code(db, ana, phone):
    now = T0 + timedelta(minutes=1)
    challenge = first_step(db, now)
    assert count(db, UserSession) == 0
    assert db.scalar(select(LoginChallenge.token_hash)) == auth.digest(challenge)

    result = finish(db, challenge, phone.code(now), now)

    assert auth.resolve(db, result.token, now=now) == ana
    assert count(db, LoginChallenge) == 0
    with pytest.raises(two_factor.ChallengeExpired):         # El primer paso vale una vez.
        finish(db, challenge, phone.recovery[0], now)


def test_a_used_code_is_not_valid_again(db, ana, phone):
    # El de la activación tampoco vale para entrar.
    with pytest.raises(two_factor.WrongCode):
        finish(db, first_step(db, T0), phone.code(T0), T0)

    now = T0 + timedelta(minutes=1)
    finish(db, first_step(db, now), phone.code(now), now)
    with pytest.raises(two_factor.WrongCode):
        finish(db, first_step(db, now), phone.code(now), now)
    # Ni uno anterior al último usado, aunque aún esté en su margen.
    with pytest.raises(two_factor.WrongCode):
        finish(db, first_step(db, now), phone.code(now - timedelta(seconds=30)), now)


def test_a_code_expires(db, ana, phone):
    now = T0 + timedelta(minutes=10)
    with pytest.raises(two_factor.WrongCode):
        finish(db, first_step(db, now), phone.code(now - timedelta(seconds=60)), now)


def test_a_recovery_code_works_once_and_however_it_is_typed(db, ana, phone):
    typed = f"  {phone.recovery[0].lower().replace('-', ' ')} "
    finish(db, first_step(db, T0), typed, T0)

    assert two_factor.status(db, ana).recovery_codes_left == 9
    with pytest.raises(two_factor.WrongCode):
        finish(db, first_step(db, T0), phone.recovery[0], T0)
    finish(db, first_step(db, T0), phone.recovery[1], T0)


def test_the_recovery_codes_of_someone_else_do_not_work(db, ana, phone):
    bea = auth.create_user(db, email="bea@tienda.example", display_name="Bea", password=PASSWORD)
    of_bea = Phone(db, bea)
    with pytest.raises(two_factor.WrongCode):
        finish(db, first_step(db, T0), of_bea.recovery[0], T0)
    assert two_factor.status(db, bea).recovery_codes_left == 10


def test_the_second_step_expires_after_five_minutes(db, ana, phone):
    challenge = first_step(db, T0)
    late = T0 + timedelta(minutes=5)
    with pytest.raises(two_factor.ChallengeExpired):
        finish(db, challenge, phone.code(late), late)
    with pytest.raises(two_factor.ChallengeExpired):
        finish(db, "inventado", phone.code(late), late)


def test_five_wrong_codes_make_it_wait_even_with_the_right_password_again(db, ana, phone):
    now = T0 + timedelta(minutes=1)
    # Acertar la contraseña entre medias no da más intentos.
    for _ in range(5):
        with pytest.raises(two_factor.WrongCode):
            finish(db, first_step(db, now), "000000", now)
    with pytest.raises(two_factor.TooManyCodes, match="15 minutos"):
        finish(db, first_step(db, now), phone.code(now), now)
    with pytest.raises(two_factor.TooManyCodes):
        finish(db, first_step(db, now), phone.recovery[0], now)

    later = now + timedelta(minutes=15)
    assert finish(db, first_step(db, later), phone.code(later), later).token


def test_a_right_code_forgets_the_wrong_ones(db, ana, phone):
    now = T0 + timedelta(minutes=1)
    for minute in range(1, 4):
        now = T0 + timedelta(minutes=minute)
        for _ in range(4):
            with pytest.raises(two_factor.WrongCode):
                finish(db, first_step(db, now), "000000", now)
        finish(db, first_step(db, now), phone.code(now), now)


def test_a_new_password_by_mail_does_not_skip_the_second_step(db, ana, phone):
    now = T0 + timedelta(minutes=1)
    for _ in range(5):
        with pytest.raises(two_factor.WrongCode):
            finish(db, first_step(db, now), "000000", now)
    old_challenge = first_step(db, now)

    password_reset.reset(db, password_reset.request(db, EMAIL, now=now), password="nueva-de-ana-1", now=now)

    result = auth.login(db, email=EMAIL, password="nueva-de-ana-1", now=now)
    assert result.token is None
    # Ni da más intentos con los códigos, ni vale el primer paso hecho con la contraseña anterior.
    with pytest.raises(two_factor.TooManyCodes):
        finish(db, result.challenge, phone.code(now), now)
    later = now + timedelta(minutes=15)
    with pytest.raises(two_factor.ChallengeExpired):
        finish(db, old_challenge, phone.code(later), now)


def test_changing_the_password_cancels_a_half_done_login(db, ana, phone):
    challenge = first_step(db, T0)
    auth.change_password(db, ana, current=PASSWORD, new="nueva-de-ana-1", keep="")
    with pytest.raises(two_factor.ChallengeExpired):
        finish(db, challenge, phone.recovery[0], T0)


# --- Sin la clave de .env ----------------------------------------------------------

@pytest.mark.parametrize("cipher", [None, Fernet(Fernet.generate_key())], ids=["sin clave", "con otra"])
def test_without_the_key_the_account_stays_closed_but_recovery_codes_open_it(db, ana, phone, cipher):
    now = T0 + timedelta(minutes=1)
    for _ in range(6):          # No es culpa de quien entra: no gasta intentos.
        with pytest.raises(two_factor.CannotCheckCodes, match="recuperación"):
            finish(db, first_step(db, now), phone.code(now), now, cipher=cipher)
    assert finish(db, first_step(db, now), phone.recovery[0], now, cipher=cipher).token


# --- Aceptar una invitación también es entrar ----------------------------------------

@pytest.fixture
def invited(db, make_company, access_to):
    owner = access_to(make_company("Tienda Norte"))
    return invitations.create_invitation(db, access=owner, email=EMAIL, role=Role.ANALYST, now=T0)


def test_accepting_an_invitation_asks_for_the_code_too(db, ana, phone, invited):
    result = invitations.accept(db, invited.token, password=PASSWORD, now=T0)
    assert result.token is None
    company_id = invitations.describe(db, invited.token, now=T0).company_id     # Sigue sin aceptar.

    opened = finish(db, result.challenge, phone.recovery[0], T0)

    assert auth.resolve(db, opened.token, now=T0) == ana
    assert require_access(db, user_id=ana.id, company_id=company_id).role == Role.ANALYST
    with pytest.raises(invitations.InvitationNotFound):
        invitations.describe(db, invited.token, now=T0)


def test_an_invitation_revoked_meanwhile_is_not_accepted(db, ana, phone, invited):
    result = invitations.accept(db, invited.token, password=PASSWORD, now=T0)
    db.execute(text("DELETE FROM invitations"))
    with pytest.raises(two_factor.ChallengeExpired):
        finish(db, result.challenge, phone.recovery[0], T0)
    assert count(db, UserSession) == 0


def test_an_invitation_that_expires_meanwhile_is_not_accepted(db, ana, phone, invited):
    just_before = invited.invitation.expires_at - timedelta(minutes=1)
    result = invitations.accept(db, invited.token, password=PASSWORD, now=just_before)
    with pytest.raises(invitations.InvitationNotFound):
        finish(db, result.challenge, phone.recovery[0], just_before + timedelta(minutes=2))
    assert count(db, UserSession) == 0


# --- Quitarla ------------------------------------------------------------------------

def test_turning_it_off_asks_for_the_password_and_leaves_nothing(db, ana, phone):
    challenge = first_step(db, T0)
    with pytest.raises(auth.WrongPassword):
        two_factor.disable(db, ana, password="no-es-la-suya")
    assert two_factor.status(db, ana).enabled

    two_factor.disable(db, ana, password=PASSWORD)

    assert [count(db, m) for m in (TwoFactor, RecoveryCode, LoginChallenge)] == [0, 0, 0]
    assert auth.login(db, email=EMAIL, password=PASSWORD, now=T0).token
    # Quien se quedó a medias con la contraseña no entra por haberla quitado.
    with pytest.raises(two_factor.ChallengeExpired):
        finish(db, challenge, "000000", T0)


def test_the_sweep_deletes_what_was_left_halfway(db, ana, phone):
    bea = auth.create_user(db, email="bea@tienda.example", display_name="Bea", password=PASSWORD)
    two_factor.begin(db, bea, password=PASSWORD, cipher=CIPHER, now=T0)
    first_step(db, T0)

    two_factor.purge_expired(db, now=T0 + timedelta(minutes=4))
    assert (count(db, TwoFactor), count(db, LoginChallenge)) == (2, 1)
    two_factor.purge_expired(db, now=T0 + timedelta(minutes=30))
    assert (count(db, TwoFactor), count(db, LoginChallenge)) == (1, 0)
    assert two_factor.status(db, ana).enabled


# --- A la vez --------------------------------------------------------------------------

def test_the_same_code_sent_twice_at_once_opens_one_session(engine):
    """Quien ve el código y lo envía al mismo tiempo que su dueño no entra también."""
    with Session(engine) as session:
        user = auth.create_user(session, email="a-la-vez@tienda.example", display_name="Ana",
                                password=PASSWORD)
        phone = Phone(session, user)
        now = T0 + timedelta(minutes=1)
        challenges = [auth.login(session, email=user.email, password=PASSWORD, now=now).challenge
                      for _ in range(4)]
    start = threading.Barrier(4)

    def enter(challenge) -> bool:
        with Session(engine) as session:
            start.wait()
            try:
                return bool(finish(session, challenge, phone.code(now), now).token)
            except two_factor.WrongCode:
                return False

    try:
        with ThreadPoolExecutor(4) as pool:
            assert sorted(pool.map(enter, challenges)) == [False, False, False, True]
    finally:
        with Session(engine) as session:
            session.execute(delete(User).where(User.email == "a-la-vez@tienda.example"))
            session.commit()
