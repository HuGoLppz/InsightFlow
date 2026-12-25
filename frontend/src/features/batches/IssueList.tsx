/**
 * Las incidencias de una carga, por páginas (paginación por cursor, T19) y
 * filtradas por nivel: primero las de toda la carga, después por fila.
 */

import { useInfiniteQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { IssueLevel } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { asSentence, formatInteger } from '../../format'
import { LEVEL_LABELS } from '../../labels'
import { fieldLabel } from '../imports/fields'

const LEVEL_BADGE: Record<IssueLevel, string> = {
  error: 'badge-bad',
  warning: 'badge-warn',
  info: 'badge-info',
}

const PAGE_SIZE = 50

export function IssueList({ companyId, batchId }: { companyId: string, batchId: string }) {
  const api = useApi()
  const [level, setLevel] = useState<IssueLevel | ''>('')

  const issues = useInfiniteQuery({
    queryKey: ['issues', companyId, batchId, level],
    queryFn: ({ pageParam }) => api.listIssues(companyId, batchId, {
      level: level || undefined, cursor: pageParam, limit: PAGE_SIZE,
    }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })

  const total = issues.data?.pages[0].total ?? 0
  const items = issues.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <section aria-labelledby="batch-issues" className="card stack">
      <div className="row step-head">
        <div>
          <h2 id="batch-issues">Incidencias</h2>
          {issues.isSuccess && (
            <p className="muted small">
              {total === 0 ? 'Sin incidencias.' : `${formatInteger(total)} ${total === 1 ? 'incidencia' : 'incidencias'}.`}
            </p>
          )}
        </div>
        <div className="field field-inline">
          <label htmlFor="issue-level">Nivel</label>
          <select id="issue-level" className="select" value={level}
                  onChange={(e) => setLevel(e.target.value as IssueLevel | '')}>
            <option value="">Todos</option>
            <option value="error">Errores</option>
            <option value="warning">Advertencias</option>
            <option value="info">Información</option>
          </select>
        </div>
      </div>

      {issues.isPending && <p className="muted">Cargando incidencias…</p>}
      <ErrorMessage error={issues.error} />

      {items.length > 0 && (
        <div className="table-wrap">
          <table className="table table-records">
            <caption className="visually-hidden">Incidencias</caption>
            <thead>
              <tr>
                <th scope="col">Nivel</th>
                <th scope="col" className="num">Fila</th>
                <th scope="col">Campo</th>
                <th scope="col">Mensaje</th>
              </tr>
            </thead>
            <tbody>
              {items.map((issue, index) => (
                <tr key={index}>
                  <td><span className={`badge ${LEVEL_BADGE[issue.level]}`}>{LEVEL_LABELS[issue.level]}</span></td>
                  <td className="num" data-label={issue.row === null ? undefined : 'Fila'}>{issue.row ?? 'Toda la carga'}</td>
                  <td data-label="Campo">{issue.field === null ? '—' : fieldLabel(issue.field)}</td>
                  <td className="cell-wide">{asSentence(issue.message)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {issues.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={issues.isFetchingNextPage}
                  onClick={() => void issues.fetchNextPage()}>
            Ver más incidencias
          </button>
        </div>
      )}
    </section>
  )
}
