import { QueryClientContext } from '@tanstack/react-query'
import { useContext } from 'react'
import { asSentence } from '../format'
import { t } from '../i18n'
import { AlertIcon } from './icons'

/**
 * Un error para el usuario, anunciado por los lectores de pantalla. Si es de una consulta, se
 * puede volver a pedir desde aquí, con las demás que hayan fallado; el de un formulario se
 * repite con su propio botón.
 */
export function ErrorMessage({ error }: { error: Error | null }) {
  const client = useContext(QueryClientContext)
  if (!error) return null
  const asked = client?.getQueryCache().getAll().some((query) => query.state.error === error)
  return (
    <div role="alert" className="alert">
      <AlertIcon />
      <div className="alert-body">
        <p>{asSentence(error.message)}</p>
        {asked && (
          <button type="button" className="btn btn-secondary btn-sm"
                  onClick={() => void client?.refetchQueries({ type: 'active', predicate: (query) => query.state.status === 'error' })}>
            {t('Volver a intentarlo')}
          </button>
        )}
      </div>
    </div>
  )
}
