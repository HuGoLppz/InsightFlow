/**
 * Las incidencias de una carga, por páginas (paginación por cursor, T19) y
 * filtradas por nivel: primero las de toda la carga, después por fila.
 */

import { useInfiniteQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { IssueLevel } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatInteger } from '../../format'
import { LEVEL_LABELS } from '../../labels'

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
    <section aria-labelledby="batch-issues">
      <h4 id="batch-issues">Incidencias</h4>
      <p>
        <label htmlFor="issue-level">Nivel</label>{' '}
        <select id="issue-level" value={level} onChange={(e) => setLevel(e.target.value as IssueLevel | '')}>
          <option value="">Todos</option>
          <option value="error">Errores</option>
          <option value="warning">Advertencias</option>
          <option value="info">Información</option>
        </select>
      </p>

      {issues.isPending && <p>Cargando incidencias…</p>}
      <ErrorMessage error={issues.error} />
      {issues.isSuccess && (
        <p>{total === 0 ? 'Sin incidencias.' : `${formatInteger(total)} ${total === 1 ? 'incidencia' : 'incidencias'}.`}</p>
      )}

      {items.length > 0 && (
        <table>
          <caption>Incidencias</caption>
          <thead>
            <tr>
              <th scope="col">Nivel</th>
              <th scope="col">Fila</th>
              <th scope="col">Campo</th>
              <th scope="col">Mensaje</th>
            </tr>
          </thead>
          <tbody>
            {items.map((issue, index) => (
              <tr key={index}>
                <td>{LEVEL_LABELS[issue.level]}</td>
                <td>{issue.row ?? 'Toda la carga'}</td>
                <td>{issue.field ?? '—'}</td>
                <td>{issue.message}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {issues.hasNextPage && (
        <button type="button" disabled={issues.isFetchingNextPage} onClick={() => void issues.fetchNextPage()}>
          Ver más incidencias
        </button>
      )}
    </section>
  )
}
