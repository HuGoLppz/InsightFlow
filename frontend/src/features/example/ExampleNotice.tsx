/** El aviso del panel de la empresa de ejemplo (D92): sus datos son inventados. */

import type { Company } from '../../api/types'
import { canDeleteCompany } from '../../permissions'
import { DeleteExample } from './DeleteExample'
import { useLeaveCompany } from './useExample'
import './Example.css'
import { t } from '../../i18n'

export function ExampleNotice({ company }: { company: Company }) {
  const leave = useLeaveCompany()
  if (!company.is_example) return null
  return (
    <div className="notice example-notice">
      <p>
        <strong>{t('Los datos de esta empresa son inventados.')}</strong>{' '}{t('Sirven para probar la aplicación: aquí no se importa nada.')}
      </p>
      <div className="example-actions">
        <button type="button" className="btn btn-primary btn-sm" onClick={leave}>{t('Crear mi empresa')}</button>
        {canDeleteCompany(company) && <DeleteExample company={company} className="btn btn-secondary btn-sm" />}
      </div>
    </div>
  )
}
