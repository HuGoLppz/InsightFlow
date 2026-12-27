"""Borrar la propia cuenta (D62).

Desaparecen la cuenta, sus sesiones y su acceso a las empresas. Las cargas que hizo y
las invitaciones que envió son de cada empresa: se quedan, sin decir quién las hizo.

Una empresa nunca se queda sin propietario (D46): quien es el único de alguna tiene que
nombrar a otro o borrar la empresa antes.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.i18n import _
from app.models import Company, CompanyMembership, Role, User
from app.services import activity
from app.services.activity import Action
from app.services import auth
from app.services.errors import Conflict


def delete_account(session: Session, user: User, *, password: str) -> None:
    """Borra la cuenta pidiendo la contraseña. Hace commit."""
    auth.check_password(session, user, password)
    # El mismo bloqueo que los cambios de miembros (members.py), y siempre en el mismo
    # orden: dos propietarios que se van a la vez no dejan la empresa sin ninguno.
    session.execute(
        select(Company.id)
        .join(CompanyMembership, CompanyMembership.company_id == Company.id)
        .where(CompanyMembership.user_id == user.id, CompanyMembership.role == Role.OWNER)
        .order_by(Company.id).with_for_update(of=Company))
    names = _companies_without_another_owner(session, user)
    if names:
        listed = ", ".join(_("«{name}»", name=name) for name in names)
        raise Conflict(_("eres el único propietario de {companies}: antes, haz propietario a otra "
                         "persona o borra la empresa", companies=listed))
    for company_id in session.scalars(select(CompanyMembership.company_id)
                                      .where(CompanyMembership.user_id == user.id)):
        activity.record(session, company_id=company_id, user_id=user.id,
                        action=Action.MEMBER_ACCOUNT_DELETED)
    session.flush()     # Antes de borrar la cuenta: al hacerlo, el apunte se queda sin nombre.
    session.delete(user)
    session.commit()


def _companies_without_another_owner(session: Session, user: User) -> list[str]:
    mine, other = aliased(CompanyMembership), aliased(CompanyMembership)
    another_owner = select(other.user_id).where(
        other.company_id == mine.company_id, other.role == Role.OWNER, other.user_id != user.id)
    return list(session.scalars(
        select(Company.name).join(mine, mine.company_id == Company.id)
        # Una empresa que ya se está borrando (D61) no retiene a su propietario.
        .where(mine.user_id == user.id, mine.role == Role.OWNER, Company.delete_after.is_(None),
               ~another_owner.exists())
        .order_by(Company.name, Company.id)))
