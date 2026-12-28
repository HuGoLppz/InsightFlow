/** La página de una carga: `/empresas/:id/cargas/:carga` (T29). */

import { Link, useParams } from 'react-router'
import type { Company } from '../../api/types'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatDateTime } from '../../format'
import { BatchReview } from './BatchReview'
import { useBatch } from './batchStatus'
import './Batches.css'
import { t } from '../../i18n'

type Props = {
  company: Company
  /** Cada cuánto se consulta el estado de una carga en proceso. */
  pollMs?: number
}

export function BatchPage({ company, pollMs = 1500 }: Props) {
  const { batchId = '' } = useParams()
  const batch = useBatch(company, batchId, pollMs)

  return (
    <>
      <PageHeader title={batch.data?.source_filename ?? t('Carga')}
                  back={<Link to={`/empresas/${company.id}/datos/cargas`} className="back-link">{t('← Cargas')}</Link>}>
        {batch.data && (
          <p>
            {t('Subida el {date}', { date: formatDateTime(batch.data.created_at, company.timezone) })}
            {batch.data.uploaded_with_key && <>{' '}{t('· llegó sola, por la clave «{key}»', { key: batch.data.uploaded_with_key })}</>}
          </p>
        )}
      </PageHeader>
      {batch.isPending && <Loading shape="page" text={t('Cargando la carga…')} />}
      <ErrorMessage error={batch.error} />
      {batch.data && <BatchReview company={company} batch={batch.data} />}
    </>
  )
}
