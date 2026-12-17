"""Empresa de la petición en PostgreSQL: seguridad a nivel de fila (etapa E, tarea E11).

Una petición de la API para una empresa llama a enter_company. Desde ese momento,
cada transacción de la sesión empieza con:

    SET LOCAL ROLE insightflow_app;
    SELECT set_config('app.company_id', '<empresa>', true);

y las políticas de las tablas (migración de esta tarea) solo dejan ver y
escribir filas de esa empresa, aunque una consulta olvide el filtro. Es una
segunda barrera: el código sigue filtrando por empresa en cada consulta.

Las dos órdenes son locales a la transacción (`LOCAL`, `true`): terminan con ella
y funcionan detrás de PgBouncer en modo transacción. Por eso se repiten al
empezar cada transacción (evento after_begin), también después de un commit a
mitad de la petición.

Sin enter_company, la sesión trabaja con el rol con que se conectó, el
propietario de las tablas, al que las políticas no se aplican: así trabajan el
trabajador y los scripts, que atienden a todas las empresas.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Connection, event, text
from sqlalchemy.orm import Session, SessionTransaction

APP_ROLE = "insightflow_app"
_KEY = "company_id"


def enter_company(session: Session, company_id: uuid.UUID) -> None:
    """Desde ahora, la sesión solo ve y escribe filas de esta empresa."""
    session.info[_KEY] = str(company_id)
    _apply(session.connection(), session.info[_KEY])


def leave_company(session: Session) -> None:
    """Vuelve al rol de la conexión, en una sesión que sigue usándose después.

    Una petición de la API no la necesita: al cerrar la sesión, el rollback ya
    termina la transacción. La usan los tests, que comparten la sesión con las
    peticiones y la siguen usando con el rol propietario."""
    if session.info.pop(_KEY, None) is None:
        return
    connection = session.connection()
    connection.execute(text("RESET ROLE"))
    connection.execute(text("SELECT set_config('app.company_id', '', true)"))


def _apply(connection: Connection, company_id: str) -> None:
    connection.execute(text("SELECT set_config('app.company_id', :company, true)"),
                       {"company": company_id})
    connection.execute(text(f"SET LOCAL ROLE {APP_ROLE}"))


@event.listens_for(Session, "after_begin")
def _reapply_on_begin(session: Session, transaction: SessionTransaction,
                      connection: Connection) -> None:
    company_id = session.info.get(_KEY)
    if company_id is not None:
        _apply(connection, company_id)
