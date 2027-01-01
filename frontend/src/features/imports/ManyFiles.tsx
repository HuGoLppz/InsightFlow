/**
 * Varios archivos de una vez (D139): se leen y se importan uno detrás de otro. Solo se importa
 * sin preguntar el que encaja con un perfil y nada más que uno; los demás se dejan para hacerlos
 * a mano, uno a uno, con el asistente de siempre.
 */

import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { ApiError } from '../../api/client'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { t, tn } from '../../i18n'
import { refusal } from './refusal'

type State =
  | { kind: 'waiting' | 'working' | 'by_hand' }
  | { kind: 'done', batchId: string, profile: string }
  | { kind: 'repeated', batchId: string }
  | { kind: 'failed', message: string }

/** La empresa ya tiene muchas cargas leyéndose: se espera y se vuelve a probar. */
const BUSY = 429
const TRIES = 60

export function ManyFiles({ company, files, onByHand, onOthers, waitMs = 5000 }: {
  company: Company, files: File[],
  /** Seguir con uno en el asistente. */
  onByHand: (file: File) => void
  onOthers: () => void
  waitMs?: number
}) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [states, setStates] = useState<State[]>(() => files.map(() => ({ kind: 'waiting' })))
  const started = useRef(false)
  const gone = useRef(false)

  useEffect(() => {
    gone.current = false
    return () => { gone.current = true }
  }, [])

  useEffect(() => {
    if (started.current) return
    started.current = true
    const set = (at: number, state: State) => setStates((all) => all.map((old, i) => (i === at ? state : old)))

    async function importOne(file: File): Promise<State> {
      const wrong = refusal(file)
      if (wrong !== null) return { kind: 'failed', message: wrong }
      const fits = (await api.inspectImport(company.id, file)).profiles.filter((p) => p.fits)
      if (fits.length !== 1) return { kind: 'by_hand' }
      for (let tries = 1; ; tries++) {
        try {
          const batch = await api.uploadImport(company.id, { file, profileId: fits[0].id })
          return { kind: 'done', batchId: batch.id, profile: fits[0].name }
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== BUSY || tries >= TRIES || gone.current) throw error
          await new Promise((resolve) => setTimeout(resolve, waitMs))
        }
      }
    }

    void (async () => {
      for (const [at, file] of files.entries()) {
        if (gone.current) return
        set(at, { kind: 'working' })
        try {
          set(at, await importOne(file))
        } catch (error) {
          const previous = error instanceof ApiError && error.body?.previous_batch_id
          set(at, previous ? { kind: 'repeated', batchId: String(previous) }
            : { kind: 'failed', message: error instanceof Error ? error.message : String(error) })
        }
      }
      void queryClient.invalidateQueries({ queryKey: ['batches', company.id] })
    })()
    // Una sola vez: los archivos no cambian mientras se ve esta pantalla.
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const pending = states.filter(({ kind }) => kind === 'waiting' || kind === 'working').length
  const done = states.filter(({ kind }) => kind === 'done').length

  return (
    <section className="stack" aria-labelledby="many-files">
      <h2 id="many-files">{pending > 0 ? t('Importando {n} archivos', { n: files.length }) : t('Archivos importados')}</h2>
      <p role="status">
        {pending > 0
          ? tn('Falta {n} archivo. No cierres esta página hasta que termine.', 'Faltan {n} archivos. No cierres esta página hasta que termine.', { n: pending })
          : tn('Se ha importado {n} archivo de {total}.', 'Se han importado {n} archivos de {total}.', { n: done, total: files.length })}
      </p>
      <ul className="misfit-list">
        {files.map((file, at) => (
          <li key={`${at}-${file.name}`} aria-label={file.name}>
            <span>
              <strong>{file.name}</strong>
              <span className="muted">{describe(states[at])}</span>
            </span>
            {(() => {
              const state = states[at]
              if (state.kind === 'done' || state.kind === 'repeated') {
                return <Link to={`/empresas/${company.id}/datos/cargas/${state.batchId}`}>{t('Ver la carga')}</Link>
              }
              return state.kind === 'by_hand' && pending === 0 && (
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => onByHand(file)}>{t('Importarlo')}</button>
              )
            })()}
          </li>
        ))}
      </ul>
      {pending === 0 && (
        <div className="row">
          <Link to={`/empresas/${company.id}/datos/cargas`} className="btn btn-primary">{t('Ver las cargas')}</Link>
          <button type="button" className="btn btn-ghost" onClick={onOthers}>{t('Importar otros archivos')}</button>
        </div>
      )}
    </section>
  )
}

function describe(state: State): string {
  switch (state.kind) {
    case 'waiting': return t('En espera')
    case 'working': return t('Leyendo e importando…')
    case 'by_hand': return t('No está claro cómo leerlo: impórtalo aparte para decirlo.')
    case 'repeated': return t('Ya estaba importado.')
    case 'done': return t('Importado con «{name}».', { name: state.profile })
    case 'failed': return state.message
  }
}
