/**
 * El campo del buscador (D87), con el patrón «combobox»: el foco no sale del campo, las flechas
 * recorren los resultados y un lector de pantalla oye cuántos hay y cuál está señalado.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useId, useState, type KeyboardEvent, type Ref } from 'react'
import { useNavigate } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, SearchResults } from '../../api/types'
import { SearchIcon } from '../../components/icons'
import './search.css'
import { t, tn } from '../../i18n'

const MIN_CHARS = 2
const PAUSE_MS = 200

type Option = { key: string, label: string, detail?: string, to: string }

export function SearchBox({ company, inputRef, onNavigate }: {
  company: Company, inputRef?: Ref<HTMLInputElement>, onNavigate?: () => void,
}) {
  const api = useApi()
  const navigate = useNavigate()
  const id = useId()
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const term = text.trim()
  const asked = useSettled(term)

  const results = useQuery({
    queryKey: ['search', company.id, asked],
    queryFn: () => api.search(company.id, asked),
    enabled: asked.length >= MIN_CHARS,
    placeholderData: keepPreviousData,
  })
  const current = asked === term && !results.isPlaceholderData
  const shown = open && term.length >= MIN_CHARS
  const groups = shown && results.data ? grouped(company, results.data) : []
  const options = groups.flatMap((group) => group.options)
  const selected = options[active]
  const optionId = (option: Option) => `${id}-${option.key}`

  let status = ''
  if (shown) {
    if (results.isError) status = results.error.message
    else if (!current || results.isPending) status = t('Buscando…')
    else if (options.length === 0) status = t('Nada coincide con «{term}».', { term })
    else status = tn('{n} resultado', '{n} resultados', { n: options.length })
  }

  function go(option: Option) {
    setText('')
    setActive(-1)
    onNavigate?.()
    navigate(option.to)
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && options.length > 0) {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActive(active < 0 && step < 0 ? options.length - 1 : (active + step + options.length) % options.length)
    } else if (event.key === 'Enter' && shown && options.length > 0) {
      event.preventDefault()
      go(selected ?? options[0])
    } else if (event.key === 'Escape' && text) {
      // Con algo escrito, Escape lo borra y no llega a cerrar la ventana.
      event.preventDefault()
      setText('')
      setActive(-1)
    }
  }

  return (
    <div className="search" onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false) }}>
      <div className="search-field">
        <SearchIcon />
        <input ref={inputRef} type="search" className="input" role="combobox" autoComplete="off"
               aria-label={t('Buscar clientes, productos y pedidos')} aria-autocomplete="list"
               aria-expanded={options.length > 0} aria-controls={`${id}-list`}
               aria-activedescendant={selected ? optionId(selected) : undefined}
               aria-keyshortcuts="Control+K" placeholder={t('Buscar (Ctrl+K)')} maxLength={100} value={text}
               onChange={(e) => { setText(e.target.value); setActive(-1); setOpen(true) }}
               onFocus={() => setOpen(true)} onKeyDown={onKeyDown} />
      </div>
      <div id={`${id}-list`} role="listbox" aria-label={t('Resultados')} className="search-results"
           hidden={options.length === 0}>
        {groups.map((group) => (
          <div key={group.title} role="group" aria-labelledby={`${id}-${group.title}`}>
            <div id={`${id}-${group.title}`} role="presentation" className="search-group">{group.title}</div>
            {group.options.map((option) => (
              <div key={option.key} id={optionId(option)} role="option" className="search-option"
                   aria-selected={option === selected}
                   // El foco se queda en el campo.
                   onMouseDown={(e) => e.preventDefault()} onClick={() => go(option)}>
                <span>{option.label}</span>
                {option.detail && <small>{option.detail}</small>}
              </div>
            ))}
          </div>
        ))}
      </div>
      {shown && (options.length === 0 || !current) && <p className="search-status muted small" aria-hidden="true">{status}</p>}
      <span className="visually-hidden" aria-live="polite">{status}</span>
    </div>
  )
}

/** El texto, cuando se ha dejado de teclear un momento: no se pide una búsqueda por tecla. */
function useSettled(text: string): string {
  const [settled, setSettled] = useState(text)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(text), PAUSE_MS)
    return () => clearTimeout(timer)
  }, [text])
  return settled
}

function grouped(company: Company, found: SearchResults) {
  const base = `/empresas/${company.id}`
  const groups: { title: string, options: Option[] }[] = [
    {
      title: t('Clientes'),
      options: found.customers.map((c, i) => ({
        key: `c${i}`, label: c.customer_ref,
        to: `${base}/clientes/ficha?${new URLSearchParams({ cliente: c.customer_ref, moneda: c.currency })}`,
      })),
    },
    {
      title: t('Productos'),
      options: found.products.map((p, i) => ({
        key: `p${i}`, label: p.product_name ?? p.product_ref, detail: p.product_name ? p.product_ref : undefined,
        to: `${base}/productos?${new URLSearchParams({
          producto: p.product_ref, moneda: p.currency, ...(p.product_name ? { nombre: p.product_name } : {}),
        })}`,
      })),
    },
    {
      title: t('Pedidos'),
      options: found.orders.map((o, i) => ({
        key: `o${i}`, label: o.document_id,
        detail: o.loads > 1 ? tn('En {n} cargas', 'En {n} cargas', { n: o.loads }) : undefined,
        to: `${base}/pedido?${new URLSearchParams({ numero: o.document_id })}`,
      })),
    },
  ]
  return groups.filter((group) => group.options.length > 0)
}
