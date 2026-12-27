"""Límite de intentos por dirección IP: logins fallidos (T40) y cuentas nuevas (D94).

Tras 5 fallos una cuenta espera (D33), pero eso no frena a quien prueba una
contraseña en muchas cuentas. Aquí se cuentan los fallos de cada dirección, sea cual
sea la cuenta. Un login correcto no gasta intentos.

Los recuentos están en la memoria de cada proceso: con varios (uvicorn --workers N),
el límite real es hasta N veces mayor, y reiniciar los pone a cero.
"""

from __future__ import annotations

import ipaddress
import math
import threading
import time
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request

from app.i18n import _n
from app.services.auth import LoginFailed

WINDOW_S = 15 * 60


class TooManyLogins(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__(self.message(math.ceil(retry_after / 60)))
        self.retry_after = retry_after

    @staticmethod
    def message(minutes: int) -> str:
        return _n("Demasiados intentos de inicio de sesión desde tu conexión. Espera {n} minuto y "
                  "vuelve a probar.",
                  "Demasiados intentos de inicio de sesión desde tu conexión. Espera {n} minutos y "
                  "vuelve a probar.", minutes)


class TooManySignups(TooManyLogins):
    @staticmethod
    def message(minutes: int) -> str:
        return _n("Demasiados intentos de crear cuentas desde tu conexión. Espera {n} minuto y "
                  "vuelve a probar.",
                  "Demasiados intentos de crear cuentas desde tu conexión. Espera {n} minutos y "
                  "vuelve a probar.", minutes)


class LoginThrottle:
    def __init__(self, max_failures: int, window_s: float = WINDOW_S,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.max_failures = max_failures
        self.window_s = window_s
        self._clock = clock
        self._lock = threading.Lock()
        # Red -> (intentos, cuándo termina su plazo). El plazo empieza con el primero, así
        # que el orden del diccionario es el de caducidad.
        self._windows: dict[str, tuple[int, float]] = {}

    def __len__(self) -> int:
        return len(self._windows)

    def claim(self, address: str) -> bool:
        """Apunta un intento; False si la dirección ya no tiene. Se apunta antes de mirar
        la contraseña para que muchas peticiones a la vez no se salten el límite."""
        key = _network(address)
        with self._lock:
            now = self._clock()
            self._forget_finished(now)
            count, ends = self._windows.get(key, (0, now + self.window_s))
            if count >= self.max_failures:
                return False
            self._windows[key] = (count + 1, ends)
            return True

    def release(self, address: str) -> None:
        """Devuelve el intento: no era una contraseña equivocada."""
        key = _network(address)
        with self._lock:
            count, ends = self._windows.get(key, (0, 0.0))
            if count > 1:
                self._windows[key] = (count - 1, ends)
            else:
                self._windows.pop(key, None)

    def retry_after(self, address: str) -> int:
        """Segundos que faltan para que la dirección pueda volver a probar."""
        with self._lock:
            _, ends = self._windows.get(_network(address), (0, 0.0))
            return max(1, math.ceil(ends - self._clock()))

    def _forget_finished(self, now: float) -> None:
        while self._windows:
            oldest = next(iter(self._windows))
            if self._windows[oldest][1] > now:
                return
            del self._windows[oldest]


def _network(address: str) -> str:
    """La dirección o, en IPv6, su red /64: quien tiene una dirección las tiene todas."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    if ip.version == 4:
        return str(ip)
    if ip.ipv4_mapped:
        return str(ip.ipv4_mapped)
    return str(ipaddress.ip_network((int(ip), 64), strict=False))


class _Attempt:
    """`with throttle:` alrededor de un login: solo gasta el intento si la contraseña falla."""

    def __init__(self, request: Request) -> None:
        self._throttle: LoginThrottle = request.app.state.login_throttle
        self._address = request.client.host if request.client else ""

    def __enter__(self) -> None:
        if not self._throttle.claim(self._address):
            raise TooManyLogins(self._throttle.retry_after(self._address))

    def __exit__(self, exc_type, exc, traceback) -> None:
        if exc_type is None or not issubclass(exc_type, LoginFailed):
            self._throttle.release(self._address)


LoginThrottleDep = Annotated[_Attempt, Depends()]
