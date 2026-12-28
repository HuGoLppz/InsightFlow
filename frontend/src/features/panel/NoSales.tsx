/** Una pantalla de análisis sin ninguna venta confirmada: qué falta y quién puede hacerlo. */

import { Link } from 'react-router'
import type { Company } from '../../api/types'
import { t } from '../../i18n'
import { canImport, trialEnded } from '../../permissions'
import './Panel.css'

export function NoSales({ company }: { company: Company }) {
  return (
    <div className="card empty-state">
      <h2>{t('Aún no hay ventas confirmadas')}</h2>
      <p className="muted">
        {t('Las cifras aparecen cuando se importa un archivo de ventas, se revisa la carga y se confirma.')}
      </p>
      {canImport(company)
        ? <Link to={`/empresas/${company.id}/datos/importar`} className="btn btn-primary">{t('Importar un archivo')}</Link>
        : !trialEnded(company) && !company.is_example && <p className="muted">{t('Tu rol no permite importar: pide a un administrador de la empresa que lo haga.')}</p>}
    </div>
  )
}
