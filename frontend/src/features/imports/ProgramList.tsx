/**
 * «¿De qué programa viene?» (mejora 20, D97): se elige uno y sale lo suyo, o se dice a mano qué
 * es cada columna.
 *
 * La API ya ha comparado cada plantilla con el archivo (`inspection.templates`): la que
 * encaja sale marcada, ajustada a lo que trae, y pregunta lo que no se puede saber leyéndolo
 * (moneda, IVA, fechas...). Nada de eso se adivina. Si no encaja, dice cómo sacar el archivo.
 */

import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { useApi } from '../../api/context'
import type { Company, Inspection, ProfileTemplate } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { labels, t } from '../../i18n'
import { dateFormatName } from './dateFormat'

type Fit = Inspection['templates'][number]

type Props = {
  company: Company
  fits: Inspection['templates']
  available: (template: ProfileTemplate) => boolean
  pending: boolean
  onCreate: (template: ProfileTemplate) => void
  /** Decir a mano qué es cada columna. */
  onColumns: () => void
}

const OTHER = 'other'

const STATUSES = labels({
  completed: 'Una venta cobrada',
  pending: 'Un pedido sin pagar',
  cancelled: 'Un pedido anulado',
  refunded: 'Un pedido reembolsado',
})

export function ProgramList({ company, fits, available, pending, onCreate, onColumns }: Props) {
  const api = useApi()
  const templates = useQuery({ queryKey: ['profile-templates'], queryFn: api.listProfileTemplates })
  const offered = (templates.data ?? []).filter(available)
    .map((template) => ({ template, fit: fits.find((f) => f.key === template.key) }))
    // Los ejemplos con datos inventados solo salen si el archivo es suyo.
    .filter(({ template, fit }) => isShop(template) || fit?.fits)
  // Las que encajan, primero: son la propuesta.
  offered.sort((a, b) => Number(b.fit?.fits ?? false) - Number(a.fit?.fits ?? false))
  const proposed = offered.filter(({ fit }) => fit?.fits)
  const [picked, setPicked] = useState<string | null>(null)
  const current = picked ?? (proposed.length === 1 ? proposed[0].template.key : null)
  const chosen = offered.find(({ template }) => template.key === current)

  return (
    <div className="stack">
      {templates.isPending && <Loading text={t('Cargando los programas…')} />}
      <ErrorMessage error={templates.error} />
      {!templates.isPending && (
        <fieldset className="choice-list">
          <legend className="visually-hidden">{t('¿De qué programa viene?')}</legend>
          {offered.map(({ template, fit }) => (
            <Choice key={template.key} value={template.key} checked={current === template.key} onChoose={setPicked}>
              {template.definition.name}
              {fit?.fits && <span className="badge badge-good">{t('Sus columnas coinciden')}</span>}
            </Choice>
          ))}
          <Choice value={OTHER} checked={current === OTHER} onChoose={setPicked}>
            {t('De otro programa o de una hoja de cálculo')}
          </Choice>
        </fieldset>
      )}
      {chosen && (
        <Program key={chosen.template.key} company={company} template={chosen.template} fit={chosen.fit}
                 pending={pending} onCreate={onCreate} onColumns={onColumns} />
      )}
      {current === OTHER && (
        <div className="stack-sm">
          <p>{t('Verás sus columnas con ejemplos y lo que hemos entendido de cada una. Solo tendrás que contestar lo que el archivo no dice.')}</p>
          <div><ColumnsButton primary onClick={onColumns} /></div>
        </div>
      )}
    </div>
  )
}

/** Las de un programa de tienda se ajustan al archivo; las demás son ejemplos con datos inventados. */
const isShop = (template: ProfileTemplate) => template.guide?.untested ?? false

function Choice({ value, checked, onChoose, children }: {
  value: string, checked: boolean, onChoose: (value: string) => void, children: ReactNode,
}) {
  return (
    <label className="choice">
      <input type="radio" name="program" value={value} checked={checked} onChange={() => onChoose(value)} />
      <span className="choice-name">{children}</span>
    </label>
  )
}

function ColumnsButton({ primary = false, onClick }: { primary?: boolean, onClick: () => void }) {
  return (
    <button type="button" className={primary ? 'btn btn-primary' : 'btn btn-secondary'} onClick={onClick}>
      {t('Decir qué es cada columna')}
    </button>
  )
}

function Program({ company, template, fit, pending, onCreate, onColumns }: {
  company: Company, template: ProfileTemplate, fit: Fit | undefined, pending: boolean,
  onCreate: (template: ProfileTemplate) => void, onColumns: () => void,
}) {
  const { guide, definition } = template
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const shop = isShop(template)

  function submit(event: FormEvent) {
    event.preventDefault()
    onCreate(shop && fit ? { ...template, definition: answered(fit, answers, company) } : template)
  }

  if (shop && !fit?.fits) {
    return (
      <section className="stack-sm" aria-label={definition.name}>
        <p className="notice">
          {t('Este archivo no es el que exporta ese programa: le falta {columns}.', {
            columns: (fit?.missing_columns ?? []).map((column) => t('«{column}»', { column })).join(', '),
          })}
        </p>
        <p>{t('Para sacar el que hace falta:')}</p>
        <ol className="program-steps">{guide?.steps.map((step) => <li key={step}>{step}</li>)}</ol>
        <p className="muted">{t('Si es el único que tienes, puedes importarlo igual.')}</p>
        <div><ColumnsButton onClick={onColumns} /></div>
      </section>
    )
  }
  return (
    <form onSubmit={submit} className="stack" aria-label={definition.name}>
      {shop && fit && (
        <Questions fit={fit} answers={answers}
                   onChange={(key, value) => setAnswers((a) => ({ ...a, [key]: value }))} />
      )}
      {guide && guide.missing.length > 0 && (
        <div>
          <p>{t('Con este archivo no tendrás:')}</p>
          <ul className="program-steps">{guide.missing.map((item) => <li key={item}>{item}</li>)}</ul>
        </div>
      )}
      {shop && (
        <p className="muted">
          {t('Lo leemos según la documentación del programa, sin haberlo probado con un archivo real. Antes de confirmar, comprueba que las cifras cuadran con las suyas.')}
        </p>
      )}
      <div className="row">
        <button type="submit" className="btn btn-primary" disabled={pending}>
          {t('Continuar con «{name}»', { name: definition.name })}
        </button>
        <ColumnsButton onClick={onColumns} />
      </div>
    </form>
  )
}

function Questions({ fit: { key, questions }, answers, onChange }: {
  fit: Fit, answers: Record<string, string>, onChange: (key: string, value: string) => void,
}) {
  const select = (name: string, label: string, options: [string, string][]) => (
    <div className="field" key={name}>
      <label htmlFor={`${key}-${name}`}>{label}</label>
      <select id={`${key}-${name}`} required value={answers[name] ?? '?'}
              className="select" onChange={(e) => onChange(name, e.target.value)}>
        <option value="?" disabled>{t('Elige…')}</option>
        {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
      </select>
    </div>
  )
  const input = (name: string, label: string, props: object) => (
    <div className="field">
      <label htmlFor={`${key}-${name}`}>{label}</label>
      <input id={`${key}-${name}`} className="input" required value={answers[name] ?? ''}
             onChange={(e) => onChange(name, e.target.value)} {...props} />
    </div>
  )
  return (
    <div className="reading-grid">
      {questions.currency && input('currency', t('Moneda de los importes'),
        { maxLength: 3, pattern: '[A-Za-z]{3}', placeholder: 'EUR', title: t('Tres letras, como EUR') })}
      {questions.tax_rate && input('tax_rate', t('IVA que llevan los importes (%)'),
        { type: 'number', min: 0, max: 99.99, step: 'any' })}
      {questions.decimal_separator && select('decimal', t('Cómo se escriben los decimales'),
        [[',', t('Con coma: 1.234,50')], ['.', t('Con punto: 1,234.50')]])}
      {questions.date_formats.length > 0 && select('date', t('Cómo se escriben las fechas'),
        questions.date_formats.map((format) => [format, dateFormatName(format)]))}
      {questions.statuses.map((status) => select(`status:${status}`, t('El estado «{status}» es', { status }),
        Object.entries(STATUSES)))}
    </div>
  )
}

/** La plantilla ajustada al archivo, con lo que ha contestado el usuario. */
function answered(fit: Fit, answers: Record<string, string>, company: Company): ProfileTemplate['definition'] {
  const { questions } = fit
  const definition = { ...fit.definition, timezone: company.timezone } as Record<string, unknown>
  if (questions.currency) definition.currency = answers.currency.toUpperCase()
  if (questions.tax_rate) definition.default_tax_rate = answers.tax_rate
  if (questions.decimal_separator) {
    definition.decimal_separator = answers.decimal
    definition.thousands_separator = answers.decimal === ',' ? '.' : ','
  }
  if (questions.date_formats.length > 0) definition.date_format = answers.date || null
  if (questions.statuses.length > 0) {
    definition.status_values = {
      ...(definition.status_values as Record<string, string>),
      ...Object.fromEntries(questions.statuses.map((s) => [s, answers[`status:${s}`]])),
    }
  }
  return definition as ProfileTemplate['definition']
}
