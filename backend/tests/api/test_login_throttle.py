"""Límite de intentos de login fallidos por dirección IP (T40).

La espera de D33 protege una cuenta; esto frena a quien prueba muchas cuentas
desde el mismo sitio.
"""

import pytest

from app.api.login_throttle import LoginThrottle
from app.core.config import get_settings
from app.services import auth

GOOD = {"email": "ana@tienda.example", "password": "secreta-de-ana"}


class Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def throttle(clock) -> LoginThrottle:
    return LoginThrottle(max_failures=2, window_s=900, clock=clock)


def test_after_the_maximum_the_address_waits_until_its_window_ends(throttle, clock):
    assert [throttle.claim("1.1.1.1") for _ in range(3)] == [True, True, False]
    assert throttle.claim("2.2.2.2")
    clock.now = 899
    assert not throttle.claim("1.1.1.1")
    assert throttle.retry_after("1.1.1.1") == 1
    clock.now = 900
    assert throttle.claim("1.1.1.1")


def test_an_attempt_that_did_not_fail_is_given_back(throttle):
    for _ in range(5):
        assert throttle.claim("1.1.1.1")
        throttle.release("1.1.1.1")


def test_addresses_of_the_same_ipv6_network_count_together(throttle):
    # A cada cliente se le da una red /64 entera: cambiar de dirección es gratis.
    assert throttle.claim("2001:db8::1") and throttle.claim("2001:db8::2")
    assert not throttle.claim("2001:db8::3")
    assert throttle.claim("2001:db8:0:1::1")


def test_an_ipv4_address_written_as_ipv6_is_the_same_address(throttle):
    assert throttle.claim("1.1.1.1") and throttle.claim("::ffff:1.1.1.1")
    assert not throttle.claim("1.1.1.1")
    assert throttle.claim("::ffff:2.2.2.2")


def test_finished_windows_are_forgotten(throttle, clock):
    for n in range(100):
        throttle.claim(f"10.0.0.{n}")
    clock.now = 900
    throttle.claim("1.1.1.1")
    assert len(throttle) == 1


@pytest.fixture
def two_failures(monkeypatch):
    monkeypatch.setattr(get_settings(), "login_max_failures_per_ip", 2)


@pytest.mark.db
def test_the_api_answers_429_whatever_the_account(two_failures, db, client):
    auth.create_user(db, email=GOOD["email"], display_name="Ana", password=GOOD["password"])
    for n in range(2):
        bad = {"email": f"nadie{n}@x.example", "password": "mal"}
        assert client.post("/auth/login", json=bad).status_code == 401

    response = client.post("/auth/login", json=GOOD)

    assert response.status_code == 429
    assert "Espera" in response.json()["detail"]
    assert 0 < int(response.headers["retry-after"]) <= 900
    accept = client.post("/invitations/accept", json={"token": "x", "password": "mal"})
    assert accept.status_code == 429


@pytest.mark.db
def test_successful_logins_do_not_count(two_failures, db, client):
    auth.create_user(db, email=GOOD["email"], display_name="Ana", password=GOOD["password"])
    for _ in range(4):
        assert client.post("/auth/login", json=GOOD).status_code == 200
