/** «Ajustes»: el objetivo de cada mes de un año, por moneda (D89). Propietario y administradores. */

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { TargetOwner } from '../../api/client'
import type { Company, TargetScope, YearTargets } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { useUnsaved } from '../../components/useUnsaved'
import { formatMoney } from '../../format'
import { parseAmount, writtenAmount } from './amounts'
import { yearLabel } from '../panel/period'
import { companyMonths } from './months'
import './Targets.css'
import { t } from '../../i18n'

export function TargetsCard({ company }: { company: Company }) {
  const api = useApi()
  // Sin elegir, el año de los datos, que puede no ser el de hoy: lo dice la API.
  const [chosenYear, setYear] = useState<number | null>(null)
  const [chosenCurrency, setCurrency] = useState<string | null>(null)
  // De quién: vacío, de la empresa; si no, «store|<clave>» o «seller|<clave>» (D122).
  const [owner, setOwner] = useState('')
  const of = ownerOf(owner)
  // Cambiar de tienda, de año o de moneda pone otro formulario: antes, se pregunta por lo escrito.
  const [dirty, setDirty] = useState(false)
  const { dialog, guard } = useUnsaved(dirty)
  const change = (go: () => void) => guard(() => { setDirty(false); go() })

  const targets = useQuery({
    queryKey: ['targets', company.id, chosenYear, owner],
    queryFn: () => api.getTargets(company.id, chosenYear ?? undefined, of),
    placeholderData: keepPreviousData,
  })
  const year = chosenYear ?? targets.data?.year
  const currencies = targets.data?.currencies.length ? targets.data.currencies : ['EUR']
  const currency = chosenCurrency ?? currencies[0]
  const years = year === undefined ? [] : [year - 1, year, year + 1]

  return (
    <SplitCard titleId="targets-title" title={t('Objetivos de ventas')}
               description={t('Ventas netas que quieres alcanzar cada mes, para toda la empresa o para cada tienda y vendedor. «Hoy» enseña cuánto se lleva del mes en curso: el del último día con ventas. Un mes en blanco no tiene objetivo.')}>
      {dialog}
      {(targets.data?.places.length ?? 0) > 0 && (
        <div className="field">
          <label htmlFor="target-owner">{t('Objetivo de')}</label>
          <select id="target-owner" className="select" value={owner} onChange={(e) => { const { value } = e.target; change(() => setOwner(value)) }}>
            <option value="">{t('Toda la empresa')}</option>
            {([['store', t('Tiendas')], ['seller', t('Vendedores')]] as const).map(([scope, title]) => {
              const places = targets.data!.places.filter((place) => place.scope === scope)
              return places.length > 0 && (
                <optgroup key={scope} label={title}>
                  {places.map((place) => (
                    <option key={place.key} value={`${scope}|${place.key}`}>
                      {place.has_targets ? t('{name} (con objetivo)', { name: place.name }) : place.name}
                    </option>
                  ))}
                </optgroup>
              )
            })}
          </select>
        </div>
      )}
      <div className="target-choice">
        <div className="field">
          <label htmlFor="target-year">{t('Año')}</label>
          <select id="target-year" className="select" value={year ?? ''} onChange={(e) => { const { value } = e.target; change(() => setYear(Number(value))) }}>
            {years.map((y) => <option key={y} value={y}>{yearLabel(y, company.year_start_month)}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="target-currency">{t('Moneda')}</label>
          <select id="target-currency" className="select" value={currency} onChange={(e) => { const { value } = e.target; change(() => setCurrency(value)) }}>
            {currencies.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
      </div>
      <ErrorMessage error={targets.error} />
      {targets.data && targets.data.year === year && !targets.isPlaceholderData
        ? (
          <>
            <YearForm key={`${year}|${currency}|${owner}`} company={company} data={targets.data} currency={currency}
                      owner={owner} onDirty={setDirty} />
            <Totals data={targets.data} currency={currency} />
          </>
        )
        : !targets.isError && <Loading />}
    </SplitCard>
  )
}

function ownerOf(owner: string): TargetOwner | undefined {
  const cut = owner.indexOf('|')
  return cut < 0 ? undefined : { scope: owner.slice(0, cut) as TargetScope, key: owner.slice(cut + 1) }
}

/** Cuánto suman en el año los de las tiendas y los de los vendedores: son independientes del de la empresa. */
function Totals({ data, currency }: { data: YearTargets, currency: string }) {
  const totals = data.totals.find((row) => row.currency === currency)
  if (!totals || (totals.stores === null && totals.sellers === null)) return null
  const amount = (value: string) => formatMoney(value, currency)
  return (
    <div className="muted small">
      <p>
        {totals.company === null
          ? t('La empresa no tiene objetivos este año en {currency}.', { currency })
          : t('Los objetivos de la empresa suman {amount} en el año.', { amount: amount(totals.company) })}
        {totals.stores !== null && <>{' '}{t('Los de las tiendas suman {amount}.', { amount: amount(totals.stores) })}</>}
        {totals.sellers !== null && <>{' '}{t('Los de los vendedores suman {amount}.', { amount: amount(totals.sellers) })}</>}
      </p>
      <p>{t('Son independientes: cambiar uno no cambia los demás.')}</p>
    </div>
  )
}

function YearForm({ company, data, currency, owner, onDirty }: {
  company: Company, data: YearTargets, currency: string, owner: string, onDirty: (dirty: boolean) => void,
}) {
  const api = useApi()
  const queryClient = useQueryClient()
  const months = companyMonths(data.year, company.year_start_month)
  const [amounts, setAmounts] = useState(() => months.map(({ number }) => {
    const saved = data.targets.find((t) => t.month === number && t.currency === currency)
    return saved ? writtenAmount(saved.amount) : ''
  }))
  const [problem, setProblem] = useState<Error | null>(null)
  const [wrongMonth, setWrongMonth] = useState<number | null>(null)
  const form = useRef<HTMLFormElement>(null)
  const save = useMutation({
    mutationFn: (parsed: (string | null)[]) => api.saveTargets(company.id, data.year, currency, parsed, ownerOf(owner)),
    onSuccess: (saved) => {
      onDirty(false)
      queryClient.setQueryData(['targets', company.id, data.year, owner], saved)
      void queryClient.invalidateQueries({ queryKey: ['targets', company.id] })
      void queryClient.invalidateQueries({ queryKey: ['target-progress', company.id] })
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    const parsed = amounts.map(parseAmount)
    const wrong = parsed.indexOf(undefined)
    setProblem(wrong < 0 ? null
      : new Error(t('{month}: escribe un importe mayor que 0, como 12000 o 12000,50.', { month: months[wrong].label })))
    setWrongMonth(wrong < 0 ? null : wrong)
    // Al mes que falla: puede quedar lejos del botón.
    if (wrong >= 0) form.current?.querySelector<HTMLInputElement>(`#target-${wrong}`)?.focus()
    if (wrong < 0) save.mutate(parsed as (string | null)[])
  }

  return (
    <form ref={form} onSubmit={submit} className="stack">
      <div className="target-months">
        {months.map(({ number, label }, index) => (
          <div className="field" key={number}>
            <label htmlFor={`target-${index}`}>{label}</label>
            <input id={`target-${index}`} className="input num" inputMode="decimal" value={amounts[index]}
                   aria-invalid={wrongMonth === index || undefined}
                   onChange={(e) => {
                     setAmounts(amounts.map((a, i) => (i === index ? e.target.value : a)))
                     save.reset()
                     setWrongMonth(null)
                     onDirty(true)
                   }} />
          </div>
        ))}
      </div>
      <ErrorMessage error={problem ?? save.error} />
      {save.isSuccess && <p role="status" className="notice">{t('Objetivos guardados.')}</p>}
      <div>
        <button type="submit" className="btn btn-primary" disabled={save.isPending}>{t('Guardar los objetivos')}</button>
      </div>
    </form>
  )
}
