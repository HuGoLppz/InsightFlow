/** El botón que crea la empresa de ejemplo (D92) y lo que se ve mientras. */

import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { useCreateExample } from './useExample'
import './Example.css'
import { t } from '../../i18n'

export function TryExample({ onCreated }: { onCreated: (company: Company) => void }) {
  const create = useCreateExample(onCreated)
  return (
    <div className="stack-sm">
      <p className="muted small">
        {t('Si no tienes tu archivo a mano, mira la aplicación con ventas inventadas. La borras cuando quieras.')}
      </p>
      <div>
        <button type="button" className="btn btn-secondary" disabled={create.isPending}
                onClick={() => create.mutate()}>
          {create.isPending ? t('Creando…') : t('Ver una empresa de ejemplo')}
        </button>
      </div>
      <ErrorMessage error={create.error} />
    </div>
  )
}
