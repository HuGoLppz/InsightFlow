"""Códigos de un solo uso por tiempo, RFC 6238 (D95, T54)."""

from datetime import datetime, timezone

import pytest

from app.services import totp

# RFC 6238, apéndice B: este secreto, con SHA-1 y 8 cifras.
SECRET = b"12345678901234567890"
VECTORS = [(59, "94287082"), (1111111109, "07081804"), (1111111111, "14050471"),
           (1234567890, "89005924"), (2000000000, "69279037"), (20000000000, "65353130")]


def at(seconds: int) -> datetime:
    return datetime.fromtimestamp(seconds, timezone.utc)


@pytest.mark.parametrize(("seconds", "expected"), VECTORS)
def test_the_codes_are_those_of_the_rfc(seconds, expected):
    assert totp.code(SECRET, seconds // 30, digits=8) == expected
    # Con 6 cifras, las que se usan aquí, son las 6 últimas.
    assert totp.code(SECRET, totp.step_at(at(seconds))) == expected[-6:]


def test_a_code_is_valid_in_its_half_minute_and_in_the_ones_next_to_it():
    # 59 s es el tramo 1. Con el reloj del móvil algo desajustado, vale en el 0 y en el 2.
    code = "287082"
    assert [totp.matching_step(SECRET, code, at(s)) for s in (0, 29, 59, 89)] == [1, 1, 1, 1]
    assert totp.matching_step(SECRET, code, at(90)) is None


@pytest.mark.parametrize("code", ["", "28708", "2870820", "28708a", "٢٨٧٠٨٢", "94287082", "-87082"])
def test_anything_that_is_not_six_digits_is_not_a_code(code):
    assert totp.matching_step(SECRET, code, at(59)) is None


def test_the_secret_is_random_and_readable_by_the_apps():
    first, second = totp.new_secret(), totp.new_secret()
    assert first != second and len(first) == 20
    assert totp.readable(SECRET) == "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert totp.uri(SECRET, account="ana+1@tienda.example") == (
        "otpauth://totp/InsightFlow:ana%2B1%40tienda.example"
        "?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ&issuer=InsightFlow&algorithm=SHA1&digits=6&period=30")
