/** Llevarse todos los datos de la empresa en un ZIP (D96). Solo el propietario. */

import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { SplitCard } from '../../components/SplitCard'
import { t } from '../../i18n'

export function DownloadDataCard({ company }: { company: Company }) {
  const api = useApi()
  return (
    <SplitCard titleId="download-data" title={t('Descargar todos los datos')}
               description={t('Un ZIP con las ventas confirmadas, los archivos que subiste y los perfiles, con un texto que explica cada cosa. No lleva los miembros.')}>
      <div className="stack">
        {/* Un enlace y no una descarga hecha aquí: así el navegador lo guarda según llega. */}
        <div>
          <a className="btn btn-secondary" href={api.dataDownloadUrl(company.id)} download>{t('Descargar el ZIP')}</a>
        </div>
        <p className="muted small">{t('Con muchas ventas puede tardar un rato en terminar.')}</p>
      </div>
    </SplitCard>
  )
}
