"""Órdenes del script de usuarios (D33): las cuentas se crean y se gestionan aquí.

    crear EMAIL [--nombre NOMBRE] [--empresa ID --rol ROL]
    clave EMAIL                               restablece la contraseña y cierra sus sesiones
    acceso EMAIL --empresa ID --rol ROL       da acceso a una empresa o cambia el rol
    quitar-dos-pasos EMAIL                    desactiva la verificación en dos pasos (D95)
    ampliar EMAIL DÍAS | --sin-limite         alarga la prueba de una cuenta y de sus empresas,
                                              o le quita la fecha de fin (D94)

La contraseña se pide dos veces y nunca se pasa como argumento: quedaría en el
historial de la terminal. Está separado del script para probarlo con la base de
datos de los tests.
"""

from __future__ import annotations

import argparse
import uuid
from collections.abc import Callable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, Role, User
from app.services import auth, trial, two_factor

ROLES = [role.value for role in Role]


class UserAdminError(Exception):
    """Un error del que usa el script: se le explica y no se cambia nada."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):        # En vez de salir del proceso, un error explicado.
        raise UserAdminError(message)


def run(argv: Sequence[str], session: Session, read_password: Callable[[str], str]) -> str:
    """Ejecuta una orden y devuelve lo que hay que mostrar."""
    args = _parser().parse_args(argv)
    if args.command == "crear":
        return _create(session, args, read_password)
    if args.command == "clave":
        user = _user(session, args.email)
        auth.set_password(session, user, _ask(read_password))
        return f"Contraseña de {user.email} cambiada. Sus sesiones abiertas se han cerrado."
    if args.command == "ampliar":
        return _extend_trial(session, args)
    if args.command == "quitar-dos-pasos":
        user = _user(session, args.email)
        if not two_factor.remove(session, user):
            raise UserAdminError(f"{user.email} no tiene activada la verificación en dos pasos")
        return (f"Verificación en dos pasos de {user.email} desactivada: entra solo con su contraseña. "
                "Puede volver a activarla desde el menú.")
    user = _user(session, args.email)
    company = _company(session, args.empresa)
    auth.grant(session, user, company, Role(args.rol))
    return f"{user.email} tiene acceso a «{company.name}» como {args.rol}."


def _create(session: Session, args, read_password) -> str:
    if (args.empresa is None) != (args.rol is None):
        raise UserAdminError("--empresa y --rol van juntos")
    company = _company(session, args.empresa) if args.empresa else None
    password = _ask(read_password)
    try:
        user = auth.create_user(session, email=args.email, display_name=args.nombre or args.email,
                                password=password)
    except ValueError as exc:
        raise UserAdminError(str(exc)) from None
    message = f"Usuario {user.email} creado."
    if company is not None:
        auth.grant(session, user, company, Role(args.rol))
        message += f" Tiene acceso a «{company.name}» como {args.rol}."
    return message


def _extend_trial(session: Session, args) -> str:
    if args.dias is not None and args.sin_limite:
        raise UserAdminError("indica los días o --sin-limite, una de las dos cosas")
    if args.dias is None and not args.sin_limite:
        raise UserAdminError("indica cuántos días se amplía, o --sin-limite")
    user = _user(session, args.email)
    try:
        if args.sin_limite:
            trial.remove_limit(session, user)
            return f"{user.email} y sus empresas quedan sin límite de tiempo."
        ends_at = trial.extend(session, user, days=args.dias)
    except ValueError as exc:
        raise UserAdminError(str(exc)) from None
    return f"La prueba de {user.email} y de sus empresas acaba ahora el {ends_at:%d/%m/%Y a las %H:%M} (UTC)."


def _ask(read_password: Callable[[str], str]) -> str:
    password = read_password("Contraseña: ")
    if password != read_password("Repítela: "):
        raise UserAdminError("las contraseñas no coinciden")
    try:
        auth.check_new_password(password)
    except ValueError as exc:
        raise UserAdminError(str(exc)) from None
    return password


def _user(session: Session, email: str) -> User:
    user = session.scalar(select(User).where(User.email == auth.normalize_email(email)))
    if user is None:
        raise UserAdminError(f"No existe ningún usuario con el email «{email}»")
    return user


def _company(session: Session, company_id: str) -> Company:
    try:
        company = session.get(Company, uuid.UUID(company_id))
    except ValueError:
        company = None
    if company is None:
        raise UserAdminError(f"No existe ninguna empresa con el identificador «{company_id}»")
    return company


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="python scripts/users.py", description="Cuentas de InsightFlow (D33).")
    commands = parser.add_subparsers(dest="command", required=True, parser_class=_Parser)
    create = commands.add_parser("crear", help="crea una cuenta; pide la contraseña")
    create.add_argument("email")
    create.add_argument("--nombre", help="nombre que se muestra; por defecto, el email")
    create.add_argument("--empresa", help="identificador de una empresa a la que darle acceso")
    create.add_argument("--rol", choices=ROLES, help="rol en esa empresa")
    password = commands.add_parser("clave", help="restablece la contraseña y cierra sus sesiones")
    password.add_argument("email")
    two_steps = commands.add_parser(
        "quitar-dos-pasos", help="desactiva la verificación en dos pasos de quien ha perdido el móvil y los códigos")
    two_steps.add_argument("email")
    extend = commands.add_parser("ampliar", help="alarga la prueba de una cuenta y de sus empresas")
    extend.add_argument("email")
    extend.add_argument("dias", nargs="?", type=int, help="días que se añaden")
    extend.add_argument("--sin-limite", action="store_true", help="que no caduquen")
    access = commands.add_parser("acceso", help="da acceso a una empresa o cambia el rol")
    access.add_argument("email")
    access.add_argument("--empresa", required=True)
    access.add_argument("--rol", required=True, choices=ROLES)
    return parser
