/**
 * Las incidencias de una carga, por páginas (paginación por cursor, T19) y
 * filtradas por nivel: primero las de toda la carga, después por fila.
 */

import { useInfiniteQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { IssueLevel } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { asSentence } from '../../format'
import { LEVEL_LABELS } from '../../labels'
import { fieldLabel } from '../imports/fields'
import { t, tn } from '../../i18n'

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
          <h2 id="batch-issues">{t('Incidencias')}</h2>
          {issues.isSuccess && (
            <p className="muted small">
              {total === 0 ? t('Sin incidencias.') : tn('{n} incidencia.', '{n} incidencias.', { n: total })}
            </p>
          )}
        </div>
        <div className="field field-inline">
          <label htmlFor="issue-level">{t('Nivel')}</label>
          <select id="issue-level" className="select" value={level}
                  onChange={(e) => setLevel(e.target.value as IssueLevel | '')}>
            <option value="">{t('Todos')}</option>
            <option value="error">{t('Errores')}</option>
            <option value="warning">{t('Advertencias')}</option>
            <option value="info">{t('Información')}</option>
          </select>
        </div>
      </div>

      {issues.isPending && <Loading shape="rows" text={t('Cargando incidencias…')} />}
      <ErrorMessage error={issues.error} />

      {items.length > 0 && (
        <div className="table-wrap">
          <table className="table table-records">
            <caption className="visually-hidden">{t('Incidencias')}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Nivel')}</th>
                <th scope="col" className="num">{t('Fila')}</th>
                <th scope="col">{t('Campo')}</th>
                <th scope="col">{t('Mensaje')}</th>
              </tr>
            </thead>
            <tbody>
              {items.map((issue, index) => (
                <tr key={index}>
                  <td><span className={`badge ${LEVEL_BADGE[issue.level]}`}>{LEVEL_LABELS[issue.level]}</span></td>
                  <td className="num" data-label={issue.row === null ? undefined : t('Fila')}>{issue.row ?? t('Toda la carga')}</td>
                  <td data-label={issue.field === null ? undefined : t('Campo')}>{issue.field === null ? '—' : fieldLabel(issue.field)}</td>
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
            {t('Ver más incidencias')}
          </button>
        </div>
      )}
    </section>
  )
}
