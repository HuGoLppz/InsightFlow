/**
 * La cabecera que ordena una tabla y, donde las filas son fichas y no hay cabecera a la
 * vista, el selector «Ordenar por» (T55). El estado lo lleva `useSort`.
 */

import { useId, type ReactNode } from 'react'
import { ArrowDownIcon, ArrowUpIcon } from './icons'
import type { Sort } from './useSort'
import { labels, tx } from '../i18n'
import './sortable.css'

export function SortHeader<Id extends string>({ sort, id, className, children }: {
  sort: Sort<Id>, id: Id, className?: string, children: ReactNode,
}) {
  const active = sort.order === id
  return (
    <th scope="col" className={className}
        aria-sort={active ? (sort.direction === 'asc' ? 'ascending' : 'descending') : undefined}>
      <button type="button" className="sort-button"
              onClick={() => active ? sort.flip() : sort.choose(id)}>
        {children}
        <span className="sort-arrow">
          {active && (sort.direction === 'asc' ? <ArrowUpIcon /> : <ArrowDownIcon />)}
        </span>
      </button>
    </th>
  )
}

const WAYS = {
  number: labels({ desc: 'De mayor a menor', asc: 'De menor a mayor' }),
  text: labels({ asc: 'De la A a la Z', desc: 'De la Z a la A' }),
  date: labels({ desc: 'Más recientes primero', asc: 'Más antiguas primero' }),
}

/** Va dentro de `table-wrap`, antes de la tabla. `what` distingue un selector de otro. */
export function SortSelect<Id extends string>({ sort, what }: { sort: Sort<Id>, what: string }) {
  const id = useId()
  return (
    <div className="sort-bar">
      <label htmlFor={id}>
        {tx('Ordenar por<hidden>: {what}</hidden>', { what, hidden: (text) => <span className="visually-hidden">{text}</span> })}
      </label>
      <select id={id} className="select" value={sort.order} onChange={(e) => sort.choose(e.target.value as Id)}>
        {sort.options.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
      </select>
      <button type="button" className="btn btn-secondary" onClick={sort.flip}>
        {sort.direction === 'asc' ? <ArrowUpIcon /> : <ArrowDownIcon />}
        {WAYS[sort.option.type][sort.direction]}
      </button>
    </div>
  )
}
