/**
 * El campo del buscador (D87), con el patrón «combobox»: el foco no sale del campo, las flechas
 * recorren los resultados y un lector de pantalla oye cuántos hay y cuál está señalado.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useId, useState, type KeyboardEvent, type Ref } from 'react'
import { useNavigate } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, OriginValues, SavedView, SearchResults } from '../../api/types'
import { SearchIcon } from '../../components/icons'
import { useScreen } from '../../components/useScreen'
import { useScreenLink } from '../filters/kept'
import { mainSections, supportSections } from '../layout/sections'
import { DIMENSIONS } from '../origins/dimensions'
import { useCustomerNames } from '../customers/CustomerNames'
import { useOriginValues } from '../origins/useOriginValues'
import { SCREENS, viewAddress } from '../saved/screens'
import './search.css'
import { t, tn } from '../../i18n'

const MIN_CHARS = 2
const PAUSE_MS = 200

// Las vistas guardadas se piden al abrir el buscador, no en cada página.
type Option = { key: string, label: string, detail?: string, to: string, state?: unknown }

export function SearchBox({ company, inputRef, onNavigate }: {
  company: Company, inputRef?: Ref<HTMLInputElement>, onNavigate?: () => void,
}) {
  const api = useApi()
  const navigate = useNavigate()
  const phone = useScreen() === 'phone'
  const id = useId()
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const term = text.trim()
  const origins = useOriginValues(company).data?.dimensions ?? []
  const hasOrigins = origins.length > 0
  const asked = useSettled(term)

  const results = useQuery({
    queryKey: ['search', company.id, asked],
    queryFn: () => api.search(company.id, asked),
    enabled: asked.length >= MIN_CHARS,
    placeholderData: keepPreviousData,
  })
  const views = useQuery({
    queryKey: ['saved-views', company.id], queryFn: () => api.listSavedViews(company.id), enabled: open,
  })
  const names = useCustomerNames(company, results.data?.customers.map((c) => c.customer_ref) ?? [])
  const link = useScreenLink(company)
  const current = asked === term && !results.isPlaceholderData
  const shown = open && term.length >= MIN_CHARS
  // Las pantallas y las vistas no esperan a la API.
  const groups = shown ? [
    ...screens(company, hasOrigins, term, link), ...savedViews(company, views.data ?? [], term), ...places(origins, term, link),
    ...(results.data ? grouped(company, results.data, names) : []),
  ] : []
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
    navigate(option.to, { state: option.state })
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
               aria-label={t('Buscar clientes, productos, pedidos y pantallas')} aria-autocomplete="list"
               aria-expanded={options.length > 0} aria-controls={`${id}-list`}
               aria-activedescendant={selected ? optionId(selected) : undefined}
               aria-keyshortcuts="Control+K" placeholder={phone ? t('Productos, clientes, pedidos…') : t('Buscar (Ctrl+K)')} maxLength={100} value={text}
               onChange={(e) => { setText(e.target.value); setActive(-1); setOpen(true) }}
               onFocus={() => setOpen(true)} onKeyDown={onKeyDown} />
      </div>
      <div id={`${id}-list`} role="listbox" aria-label={t('Resultados')} className="search-results"
           hidden={options.length === 0}>
        {groups.map((group, index) => (
          <div key={group.title} role="group" aria-labelledby={`${id}-g${index}`}>
            <div id={`${id}-g${index}`} role="presentation" className="search-group">{group.title}</div>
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

type Group = { title: string, options: Option[] }

/** Sin mayúsculas ni acentos: «periodo» encuentra «Período». */
const plain = (text: string) => text.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase()

/** Las pantallas de la aplicación cuyo nombre, o el de su sección, contiene lo escrito. */
function screens(company: Company, hasOrigins: boolean, term: string, link: (path: string) => string): Group[] {
  const options = [...mainSections(hasOrigins), ...supportSections(company)].flatMap((section) => section.pages
    .filter((page) => plain(`${section.label} ${page.label} ${page.also ?? ''}`).includes(plain(term)))
    .map((page): Option => {
      // «Hoy» y «Productos» son su primera pantalla, aunque ahí se llame «Resumen» o «Lo que se vende».
      const own = (section.id === 'today' || section.id === 'products') && page === section.pages[0]
      const label = own ? section.label : page.label
      return { key: `s${page.path}`, to: link(page.path), label, detail: label === section.label ? undefined : section.label }
    }))
  return options.length > 0 ? [{ title: t('Pantallas'), options }] : []
}

/** Las tiendas, vendedores, marcas…: abren «Hoy» solo con sus ventas. */
function places(origins: OriginValues['dimensions'], term: string, link: (path: string, own?: Record<string, string>) => string): Group[] {
  const options = origins.flatMap(({ dimension, values }) => {
    const info = DIMENSIONS.find(({ id }) => id === dimension)
    return !info ? [] : values.filter(({ name }) => name && plain(name).includes(plain(term)))
      .map(({ key, name }): Option => ({
        key: `d${info.id}-${key}`, label: name!, detail: info.label, to: link('', { [info.param]: key }),
      }))
  }).slice(0, 5)
  return options.length > 0 ? [{ title: t('Ver solo sus ventas'), options }] : []
}

function savedViews(company: Company, views: SavedView[], term: string): Group[] {
  const options = views.filter((view) => plain(view.name).includes(plain(term))).slice(0, 5).map((view): Option => ({
    key: `v${view.id}`, label: view.name, detail: SCREENS[view.screen].label,
    // Abrir una vista empieza la pantalla de nuevo (D103).
    to: viewAddress(company, view), state: { view: Date.now() },
  }))
  return options.length > 0 ? [{ title: t('Vistas guardadas'), options }] : []
}

function grouped(company: Company, found: SearchResults, names: Record<string, string>): Group[] {
  const base = `/empresas/${company.id}`
  const groups: Group[] = [
    {
      title: t('Clientes'),
      options: found.customers.map((c, i) => ({
        key: `c${i}`, label: c.customer_ref, detail: names[c.customer_ref],
        to: `${base}/clientes/ficha?${new URLSearchParams({ cliente: c.customer_ref, moneda: c.currency })}`,
      })),
    },
    {
      title: t('Productos'),
      options: found.products.map((p, i) => ({
        key: `p${i}`, label: p.product_name ?? p.product_ref, detail: p.product_name ? p.product_ref : undefined,
        to: `${base}/productos?${new URLSearchParams({
          // Con toda su historia: puede llevar meses sin venderse.
          periodo: 'all', producto: p.product_ref, moneda: p.currency, ...(p.product_name ? { nombre: p.product_name } : {}),
        })}`,
      })),
    },
    {
      title: t('Pedidos'),
      options: found.orders.map((o, i) => ({
        key: `o${i}`, label: o.document_id,
        detail: o.loads > 1 ? tn('En {n} cargas', 'En {n} cargas', { n: o.loads }) : undefined,
        to: `${base}/ventas/pedido?${new URLSearchParams({ numero: o.document_id })}`,
      })),
    },
  ]
  return groups.filter((group) => group.options.length > 0)
}
