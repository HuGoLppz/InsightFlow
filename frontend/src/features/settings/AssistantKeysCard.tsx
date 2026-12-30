/**
 * Claves para preguntar por las cifras de la empresa desde un asistente de IA, como Claude o
 * ChatGPT (D109). Solo las crea el propietario, se enseñan una vez y no hay ninguna de serie.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { AssistantKey, Company } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { CopyField } from '../../components/CopyField'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { formatDateTime } from '../../format'
import { trialEnded } from '../../permissions'
import { ConnectAssistant } from './ConnectAssistant'
import './Settings.css'
import { t } from '../../i18n'

export function AssistantKeysCard({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const queryKey = ['assistant-keys', company.id]
  const keys = useQuery({ queryKey, queryFn: () => api.listAssistantKeys(company.id) })
  const [name, setName] = useState('')
  const [customers, setCustomers] = useState(false)
  const [revoking, setRevoking] = useState<AssistantKey | null>(null)

  const create = useMutation({
    mutationFn: () => api.createAssistantKey(company.id, { name, include_customers: customers }),
    onSuccess: () => {
      setName('')
      setCustomers(false)
      void queryClient.invalidateQueries({ queryKey })
    },
  })
  const revoke = useMutation({
    mutationFn: (key: AssistantKey) => api.revokeAssistantKey(company.id, key.id),
    onSuccess: () => {
      setRevoking(null)
      void queryClient.invalidateQueries({ queryKey })
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <SplitCard titleId="assistant-keys-title" title={t('Preguntar desde un asistente de IA')}
               description={t('Con una clave, un asistente como Claude o ChatGPT puede consultar las cifras de esta empresa y responder a tus preguntas. Solo puede leer. Las cifras las calcula InsightFlow.')}>
      <div className="stack">
        <div className="notice stack">
          <p>
            {t('Lo que el asistente consulta sale de InsightFlow y llega a la empresa que lo ofrece, por ejemplo Anthropic u OpenAI. Allí se aplican sus condiciones.')}
          </p>
          <p>
            {t('Salen cifras agrupadas y los nombres de productos, categorías, tiendas, vendedores, proveedores y marcas. Nunca salen el correo de un cliente ni el nombre de un archivo.')}
          </p>
        </div>

        {keys.isPending && <Loading text={t('Cargando las claves…')} />}
        <ErrorMessage error={keys.error} />
        {keys.data?.length === 0 && (
          <p className="muted small">{t('No hay ninguna clave: ningún asistente puede consultar esta empresa.')}</p>
        )}
        {keys.data && keys.data.length > 0 && (
          <ul className="settings-list">
            {keys.data.map((key) => (
              <li key={key.id} aria-label={key.name}>
                <span className="settings-list-name">
                  {key.name}
                  <span className="muted small settings-list-detail">
                    {key.include_customers ? t('Con clientes') : t('Solo cifras agrupadas')} ·{' '}
                    {key.last_used_at
                      ? t('último uso: {date}', { date: formatDateTime(key.last_used_at, company.timezone) })
                      : t('sin usar')}
                  </span>
                  {key.status === 'without_owner' && (
                    <span className="muted small settings-list-detail">
                      {t('Ya no funciona: quien la creó no es propietario de la empresa. Crea otra.')}
                    </span>
                  )}
                </span>
                {key.status === 'revoked' && <span className="badge">{t('Revocada')}</span>}
                {key.status === 'without_owner' && <span className="badge badge-warn">{t('Sin efecto')}</span>}
                {key.status !== 'revoked' && (
                  <button type="button" className="btn btn-secondary btn-sm" aria-label={t('Revocar «{name}»', { name: key.name })}
                          onClick={() => { revoke.reset(); setRevoking(key) }}>
                    {t('Revocar')}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}

        {create.data && (
          <div role="status" className="notice stack">
            <p>{t('Copia la clave ahora: no se volverá a enseñar. Quien la tenga puede leer estas cifras.')}</p>
            <CopyField label={t('Clave de asistente nueva')} value={create.data.key} />
          </div>
        )}

        {!trialEnded(company) && (
          <form onSubmit={submit} className="stack">
            <div className="field">
              <label htmlFor="assistant-key-name">{t('Nombre de la clave de asistente')}</label>
              <input id="assistant-key-name" className="input" value={name} required maxLength={100}
                     placeholder={t('Claude de mi portátil')} onChange={(e) => setName(e.target.value)} />
            </div>
            <label className="check">
              <input type="checkbox" checked={customers} aria-describedby="assistant-customers-hint"
                     onChange={(e) => setCustomers(e.target.checked)} />
              <span>{t('Incluir a los clientes, uno a uno')}</span>
            </label>
            <p id="assistant-customers-hint" className={customers ? 'notice' : 'muted small'}>
              {t('El asistente podrá ver la ficha de cada cliente: su código, lo que compra y sus números de pedido. Son datos personales, y en algunos archivos el código es el nombre del cliente. Actívalo solo si puedes enviarlos a la empresa del asistente. Para cambiarlo después, revoca la clave y crea otra.')}
            </p>
            <ErrorMessage error={create.error} />
            <div>
              <button type="submit" className="btn btn-primary" disabled={!name.trim() || create.isPending}>
                {t('Crear la clave de asistente')}
              </button>
            </div>
          </form>
        )}

        <ConnectAssistant url={api.assistantUrl()} />
      </div>
      {revoking && (
        <ConfirmDialog title={t('¿Revocar la clave «{name}»?', { name: revoking.name })} confirmLabel={t('Revocar la clave')}
                       busy={revoke.isPending} error={revoke.error} onCancel={() => setRevoking(null)}
                       onConfirm={() => revoke.mutate(revoking)}>
          <p>
            {t('El asistente que la usa dejará de poder consultar esta empresa. Lo que ya haya leído no se puede retirar. No se puede deshacer.')}
          </p>
        </ConfirmDialog>
      )}
    </SplitCard>
  )
}
