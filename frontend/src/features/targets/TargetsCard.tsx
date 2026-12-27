/** «Ajustes»: el objetivo de cada mes de un año, por moneda (D89). Propietario y administradores. */

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company, YearTargets } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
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

  const targets = useQuery({
    queryKey: ['targets', company.id, chosenYear],
    queryFn: () => api.getTargets(company.id, chosenYear ?? undefined),
    placeholderData: keepPreviousData,
  })
  const year = chosenYear ?? targets.data?.year
  const currencies = targets.data?.currencies.length ? targets.data.currencies : ['EUR']
  const currency = chosenCurrency ?? currencies[0]
  const years = year === undefined ? [] : [year - 1, year, year + 1]

  return (
    <SplitCard titleId="targets-title" title={t('Objetivos de ventas')}
               description={t('Ventas netas que quieres alcanzar cada mes, para toda la empresa. El panel enseña cuánto se lleva del mes en curso: el del último día con ventas. Un mes en blanco no tiene objetivo.')}>
      <div className="target-choice">
        <div className="field">
          <label htmlFor="target-year">{t('Año')}</label>
          <select id="target-year" className="select" value={year ?? ''} onChange={(e) => setYear(Number(e.target.value))}>
            {years.map((y) => <option key={y} value={y}>{yearLabel(y, company.year_start_month)}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="target-currency">{t('Moneda')}</label>
          <select id="target-currency" className="select" value={currency} onChange={(e) => setCurrency(e.target.value)}>
            {currencies.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
      </div>
      <ErrorMessage error={targets.error} />
      {targets.data && targets.data.year === year
        ? <YearForm key={`${year}|${currency}`} company={company} data={targets.data} currency={currency} />
        : !targets.isError && <p className="muted">{t('Cargando…')}</p>}
    </SplitCard>
  )
}

function YearForm({ company, data, currency }: { company: Company, data: YearTargets, currency: string }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const months = companyMonths(data.year, company.year_start_month)
  const [amounts, setAmounts] = useState(() => months.map(({ number }) => {
    const saved = data.targets.find((t) => t.month === number && t.currency === currency)
    return saved ? writtenAmount(saved.amount) : ''
  }))
  const [problem, setProblem] = useState<Error | null>(null)
  const save = useMutation({
    mutationFn: (parsed: (string | null)[]) => api.saveTargets(company.id, data.year, currency, parsed),
    onSuccess: (saved) => {
      queryClient.setQueryData(['targets', company.id, data.year], saved)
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
    if (wrong < 0) save.mutate(parsed as (string | null)[])
  }

  return (
    <form onSubmit={submit} className="stack">
      <div className="target-months">
        {months.map(({ number, label }, index) => (
          <div className="field" key={number}>
            <label htmlFor={`target-${index}`}>{label}</label>
            <input id={`target-${index}`} className="input num" inputMode="decimal" value={amounts[index]}
                   onChange={(e) => {
                     setAmounts(amounts.map((a, i) => (i === index ? e.target.value : a)))
                     save.reset()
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
