"""Avisar por correo a quien lleva la instalación cuando algo falla (D148).

Sin servicios de fuera: los datos de los clientes no salen a un tercero. El correo dice dónde ha
fallado, pero nunca el mensaje del error ni los valores, que pueden llevar datos de una empresa:
para eso está el registro, que se busca con el identificador de la petición.

El mismo fallo avisa una vez por hora, y en una hora no salen más de MAX_PER_HOUR. La cuenta es de
cada proceso. Enviarlo no frena la respuesta: va en otro hilo.
"""

from __future__ import annotations

import logging
import threading
import time
import traceback
from collections import deque
from pathlib import Path

from app.core.config import ROOT_DIR, Settings
from app.services.mail import Mail, Mailer, MailError, mailer_from_settings

logger = logging.getLogger("insightflow.errors")

AGAIN_AFTER_S = 60 * 60
MAX_PER_HOUR = 10


class ErrorReporter:
    def __init__(self, mailer: Mailer, to: str, *, clock=time.monotonic) -> None:
        self.mailer, self.to, self.clock = mailer, to, clock
        self._last: dict[str, float] = {}
        self._sent: deque[float] = deque()
        self._lock = threading.Lock()

    def report(self, error: BaseException, *, where: str, reference: str | None = None,
               wait: bool = False) -> bool:
        """Si se ha enviado, o se está enviando. Nunca lanza nada."""
        try:
            places = frames(error)
            name = type(error).__name__
            if not self._may_send(f"{name} {places[-1] if places else where}"):
                return False
            mail = Mail(to=self.to, subject=f"InsightFlow: {name} en {where}", text="\n".join([     # i18n: no
                f"Ha fallado {where}: {name}.",                                                     # i18n: no
                *([f"Búscalo en el registro con request_id={reference}."] if reference else []),    # i18n: no
                "", "Dónde:", *(f"  {place}" for place in places),                                  # i18n: no
                "", "El mismo fallo no vuelve a avisar hasta dentro de una hora."]) + "\n")         # i18n: no
            sending = threading.Thread(target=self._send, args=(mail,), daemon=True)
            sending.start()
            if wait:            # El proceso se va a cerrar.
                sending.join(timeout=30)
            return True
        except Exception:       # noqa: BLE001 — avisar de un fallo no puede causar otro.
            logger.exception("No se ha podido preparar el aviso de un error")
            return False

    def _may_send(self, what: str) -> bool:
        now = self.clock()
        with self._lock:
            while self._sent and now - self._sent[0] >= AGAIN_AFTER_S:
                self._sent.popleft()
            last = self._last.get(what)
            if len(self._sent) >= MAX_PER_HOUR or (last is not None and now - last < AGAIN_AFTER_S):
                return False
            self._last = {k: t for k, t in self._last.items() if now - t < AGAIN_AFTER_S} | {what: now}
            self._sent.append(now)
            return True

    def _send(self, mail: Mail) -> None:
        try:
            self.mailer.send(mail)
        except MailError as exc:
            logger.warning("No se ha podido avisar de un error por correo: %s", exc)


def frames(error: BaseException) -> list[str]:
    """Archivo, línea y función de cada paso, sin el código ni los valores."""
    return [f"{_short(frame.filename)}:{frame.lineno} {frame.name}"
            for frame in traceback.extract_tb(error.__traceback__)][-15:]


def _short(filename: str) -> str:
    try:
        return Path(filename).relative_to(ROOT_DIR).as_posix()
    except ValueError:
        return "/".join(Path(filename).parts[-3:])


def reporter_from_settings(settings: Settings) -> ErrorReporter | None:
    mailer = mailer_from_settings(settings) if settings.errors_to else None
    return ErrorReporter(mailer, settings.errors_to) if mailer else None
