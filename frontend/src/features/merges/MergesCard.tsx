/**
 * Clientes y productos repetidos (D118): los que se parecen, unir a mano, lo ya unido y
 * separarlo. Lo ven el propietario y los administradores. Nada se une solo. Buscar los
 * parecidos recorre las ventas, así que se pide al abrirlo.
 */

import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { CodeKind, Company, Merge, MergeCandidate, MergeSuggestion } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'
import { SplitCard } from '../../components/SplitCard'
import { formatAmount, formatDateRange, formatDateTime, formatInteger } from '../../format'
import { codeLabel, KINDS, REASONS, TEXTS } from './texts'
import '../settings/Settings.css'
import './Merges.css'

export function MergesCard({ company }: { company: Company }) {
  const [shown, setShown] = useState(false)
  return (
    <SplitCard titleId="merges-title" title="Clientes y productos repetidos"
               description={'Si un cliente o un producto tiene varios códigos, únelos y contará como uno solo en '
                 + 'todas las pantallas y descargas. Tus ventas no cambian, y se puede deshacer.'}>
      {shown
        ? <Merges company={company} />
        : (
          <div>
            <button type="button" className="btn btn-secondary" onClick={() => setShown(true)}>
              Buscar repetidos
            </button>
          </div>
        )}
    </SplitCard>
  )
}

function Merges({ company }: { company: Company }) {
  const [kind, setKind] = useState<CodeKind>('customer')
  return (
    <div className="stack">
      <SegmentedField label="Qué quieres revisar" options={KINDS} value={kind} onChange={setKind} />
      <MergesOf key={kind} company={company} kind={kind} />
    </div>
  )
}

function MergesOf({ company, kind }: { company: Company, kind: CodeKind }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [done, setDone] = useState('')
  // Cambian las cifras de todas las pantallas de la empresa.
  const refresh = () => queryClient.invalidateQueries({ predicate: ({ queryKey }) => queryKey[1] === company.id })

  const merge = useMutation({
    mutationFn: (data: { code: string, main_code: string }) => api.mergeCodes(company.id, { kind, ...data }),
    onMutate: () => setDone(''),
    onSuccess: (merged) => {
      setDone(`Hecho: «${merged.code}» cuenta ahora como «${merged.main_code}».`)
      return refresh()
    },
  })
  const undo = useMutation({
    mutationFn: (row: Merge) => api.undoMerge(company.id, row.id),
    onMutate: () => setDone(''),
    onSuccess: (_, row) => {
      setDone(`Hecho: «${row.code}» vuelve a contar por separado.`)
      return refresh()
    },
  })

  return (
    <>
      <p role="status" className={done ? 'notice' : 'visually-hidden'}>{done}</p>
      <Suggestions company={company} kind={kind} merge={merge} />
      <ByHand company={company} kind={kind} merge={merge} />
      <Merged company={company} kind={kind} undo={undo} />
    </>
  )
}

type MergeAction = {
  mutate: (data: { code: string, main_code: string }, options?: { onSuccess?: () => void }) => void,
  isPending: boolean, error: Error | null, variables?: { code: string, main_code: string },
}

function Suggestions({ company, kind, merge }: { company: Company, kind: CodeKind, merge: MergeAction }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const queryKey = ['merge-suggestions', company.id, kind]
  const suggestions = useQuery({ queryKey, queryFn: () => api.getMergeSuggestions(company.id, kind) })
  const dismiss = useMutation({
    mutationFn: ({ main, other }: MergeSuggestion) =>
      api.dismissMatch(company.id, { kind, code: main.code, other_code: other.code }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey }),
  })
  const data = suggestions.data
  const busy = merge.isPending || dismiss.isPending

  return (
    <section className="stack-sm" aria-labelledby="merge-suggestions">
      <h3 id="merge-suggestions">Se parecen</h3>
      <p className="muted small">{TEXTS[kind].howAlike} Nada se une solo: decides tú.</p>
      {suggestions.isPending && <p className="muted">Buscando parecidos…</p>}
      <ErrorMessage error={suggestions.error ?? dismiss.error} />
      {data && !data.complete && <p className="notice">{TEXTS[kind].incomplete}</p>}
      {data?.items.length === 0 && <p className="muted small">{TEXTS[kind].noneAlike}</p>}
      {data && data.items.length > 0 && (
        <ul className="settings-list merge-list" aria-label="Parecidos">
          {data.items.map((item) => (
            <Suggestion key={JSON.stringify([item.main.code, item.other.code])} item={item} busy={busy} merge={merge}
                        onDismiss={() => dismiss.mutate(item)} />
          ))}
        </ul>
      )}
      {data?.more && <p className="muted small">Hay más: salen al resolver estos.</p>}
    </section>
  )
}

function Suggestion({ item, busy, merge, onDismiss }: {
  item: MergeSuggestion, busy: boolean, merge: MergeAction, onDismiss: () => void,
}) {
  const name = useId()
  const sides = [item.main, item.other]
  const [main, setMain] = useState(item.main.code)
  const code = sides.find((side) => side.code !== main)!.code
  const mine = merge.variables?.code === code && merge.variables.main_code === main

  return (
    <li>
      <fieldset className="merge-pair stack-sm">
        <legend>{REASONS[item.reason]}. ¿Con cuál te quedas?</legend>
        {sides.map((side) => (
          <label key={side.code} className="merge-side">
            <input type="radio" name={name} value={side.code} checked={main === side.code}
                   onChange={() => setMain(side.code)} />
            <span><strong>{codeLabel(side.code, side.name)}</strong><Figures side={side} /></span>
          </label>
        ))}
        {mine && <ErrorMessage error={merge.error} />}
        <div className="merge-actions">
          <button type="button" className="btn btn-primary btn-sm" disabled={busy}
                  aria-label={`Unir «${code}» a «${main}»`}
                  onClick={() => merge.mutate({ code, main_code: main })}>
            Unir
          </button>
          <button type="button" className="btn btn-secondary btn-sm" disabled={busy}
                  aria-label={`«${item.main.code}» y «${item.other.code}» no son el mismo`} onClick={onDismiss}>
            No son el mismo
          </button>
        </div>
      </fieldset>
    </li>
  )
}

function Figures({ side }: { side: MergeCandidate }) {
  return (
    <>
      {side.sales.map((s) => (
        <span key={s.currency} className="muted small settings-list-detail">
          Ventas netas: {formatAmount(s.net_sales, s.currency)} · Pedidos: {formatInteger(s.orders)}
        </span>
      ))}
      {side.first_sale && side.last_sale && (
        <span className="muted small settings-list-detail">
          Primera y última venta: {formatDateRange(side.first_sale, side.last_sale)}
        </span>
      )}
    </>
  )
}

function ByHand({ company, kind, merge }: { company: Company, kind: CodeKind, merge: MergeAction }) {
  const [code, setCode] = useState('')
  const [main, setMain] = useState('')
  const mine = merge.variables?.code === code && merge.variables.main_code === main

  function submit(event: FormEvent) {
    event.preventDefault()
    merge.mutate({ code, main_code: main }, { onSuccess: () => { setCode(''); setMain('') } })
  }

  return (
    <section aria-labelledby="merge-by-hand">
      <form className="stack-sm" onSubmit={submit}>
        <h3 id="merge-by-hand">Unir a mano</h3>
        <CodeField company={company} kind={kind} label={TEXTS[kind].repeated} value={code} onChange={setCode} />
        <CodeField company={company} kind={kind} label={TEXTS[kind].main} value={main} onChange={setMain} />
        {mine && <ErrorMessage error={merge.error} />}
        <div>
          <button type="submit" className="btn btn-primary" disabled={!code || !main || merge.isPending}>Unir</button>
        </div>
      </form>
    </section>
  )
}

/** Un código, con lo que encuentra el buscador (D87) como sugerencias. */
function CodeField({ company, kind, label, value, onChange }: {
  company: Company, kind: CodeKind, label: string, value: string, onChange: (code: string) => void,
}) {
  const api = useApi()
  const id = useId()
  const [asked, setAsked] = useState('')
  useEffect(() => {
    const timer = setTimeout(() => setAsked(value.trim()), 200)
    return () => clearTimeout(timer)
  }, [value])
  const found = useQuery({
    queryKey: ['search', company.id, asked],
    queryFn: () => api.search(company.id, asked),
    enabled: asked.length >= 2,
  })
  const options = kind === 'customer'
    ? found.data?.customers.map((c) => ({ code: c.customer_ref, name: null }))
    : found.data?.products.map((p) => ({ code: p.product_ref, name: p.product_name }))

  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input id={id} className="input" value={value} required autoComplete="off" list={`${id}-options`}
             aria-describedby={`${id}-hint`} onChange={(e) => onChange(e.target.value)} />
      <datalist id={`${id}-options`}>
        {options?.map((o) => <option key={o.code} value={o.code}>{o.name ?? o.code}</option>)}
      </datalist>
      <span id={`${id}-hint`} className="field-hint">{TEXTS[kind].hint}</span>
    </div>
  )
}

function Merged({ company, kind, undo }: {
  company: Company, kind: CodeKind,
  undo: { mutate: (row: Merge) => void, isPending: boolean, error: Error | null },
}) {
  const api = useApi()
  const merges = useInfiniteQuery({
    queryKey: ['merges', company.id, kind],
    queryFn: ({ pageParam }) => api.listMerges(company.id, kind, pageParam),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const rows = merges.data?.pages.flatMap((page) => page.items)

  return (
    <section className="stack-sm" aria-labelledby="merged-codes">
      <h3 id="merged-codes">Ya unidos</h3>
      {merges.isPending && <p className="muted">Cargando lo unido…</p>}
      <ErrorMessage error={merges.error ?? undo.error} />
      {rows?.length === 0 && <p className="muted small">Todavía no has unido ninguno.</p>}
      {rows && rows.length > 0 && (
        <>
          <p className="muted small">Al separar un código, los que ya se le habían unido se van con él.</p>
          <ul className="settings-list" aria-label="Ya unidos">
            {rows.map((row) => (
              <li key={row.id}>
                <span className="settings-list-name">
                  <strong>{codeLabel(row.code, row.name)}</strong>
                  <span className="settings-list-detail">Cuenta como {codeLabel(row.main_code, row.main_name)}</span>
                  <span className="muted small settings-list-detail">
                    {row.user_name ?? 'Usuario eliminado'} · {formatDateTime(row.created_at, company.timezone)}
                  </span>
                </span>
                <button type="button" className="btn btn-secondary btn-sm" disabled={undo.isPending}
                        aria-label={`Separar «${row.code}»`} onClick={() => undo.mutate(row)}>
                  Separar
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      {merges.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={merges.isFetchingNextPage}
                  onClick={() => void merges.fetchNextPage()}>
            Ver más
          </button>
        </div>
      )}
    </section>
  )
}
