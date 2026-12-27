"""En qué idioma se responde a cada petición (D119).

Aquí, el de la cabecera Accept-Language: la aplicación envía el que se está viendo, y un programa
que no diga nada recibe español. Si hay sesión, get_current_user (deps.py) pone después el que
eligió la persona. Middleware ASGI puro, como los demás: comparte el contexto con lo que envuelve.
"""

from starlette.types import ASGIApp, Receive, Scope, Send

from app import i18n


class LanguageMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        asked = dict(scope["headers"]).get(b"accept-language", b"").decode("latin-1")
        with i18n.use(i18n.from_header(asked)):
            await self.app(scope, receive, send)
