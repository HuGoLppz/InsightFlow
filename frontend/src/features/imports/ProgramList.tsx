/**
 * «¿De qué programa viene?» (mejora 20, D97): las plantillas incluidas, cada una con
 * cómo sacar el archivo y lo que no habrá con él.
 *
 * La API ya ha comparado cada plantilla con el archivo (`inspection.templates`): la que
 * encaja se propone la primera, ajustada a lo que trae, y pregunta lo que no se puede
 * saber leyéndolo (moneda, IVA, fechas...). Nada de eso se adivina.
 */

import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company, Inspection, ProfileTemplate } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'

type Fit = Inspection['templates'][number]

type Props = {
  company: Company
  fits: Inspection['templates']
  available: (template: ProfileTemplate) => boolean
  pending: boolean
  onCreate: (template: ProfileTemplate) => void
}

const STATUSES: [value: string, label: string][] = [
  ['completed', 'Una venta cobrada'],
  ['pending', 'Un pedido sin pagar'],
  ['cancelled', 'Un pedido anulado'],
  ['refunded', 'Un pedido reembolsado'],
]

export function ProgramList({ company, fits, available, pending, onCreate }: Props) {
  const api = useApi()
  const templates = useQuery({ queryKey: ['profile-templates'], queryFn: api.listProfileTemplates })
  const offered = (templates.data ?? []).filter(available)
    .map((template) => ({ template, fit: fits.find((f) => f.key === template.key) }))
  // Las que encajan, primero: son la propuesta.
  offered.sort((a, b) => Number(b.fit?.fits ?? false) - Number(a.fit?.fits ?? false))

  return (
    <section aria-labelledby="profile-templates" className="stack templates">
      <h3 id="profile-templates">¿De qué programa viene?</h3>
      {templates.isPending && <p className="muted">Cargando las plantillas…</p>}
      {templates.isSuccess && offered.length === 0
        && <p className="muted">La empresa ya tiene un perfil de cada plantilla incluida.</p>}
      {offered.some((o) => o.template.guide?.untested) && (
        <p className="muted small">
          Las plantillas de tiendas online no se han probado con un archivo real: se han hecho con la
          documentación oficial. Antes de confirmar la carga, revisa que las líneas y las cifras cuadran con
          las de tu programa.
        </p>
      )}
      {offered.length > 0 && (
        <ul className="template-list">
          {offered.map(({ template, fit }) => (
            <Program key={template.key} company={company} template={template} fit={fit}
                     pending={pending} onCreate={onCreate} />
          ))}
        </ul>
      )}
      <ErrorMessage error={templates.error} />
    </section>
  )
}

function Program({ company, template, fit, pending, onCreate }: {
  company: Company, template: ProfileTemplate, fit: Fit | undefined, pending: boolean,
  onCreate: (template: ProfileTemplate) => void,
}) {
  const { guide, definition } = template
  const [answers, setAnswers] = useState<Record<string, string>>({})
  // Las de un programa de tienda solo se ofrecen si el archivo encaja: se ajustan a él.
  const shop = guide?.untested ?? false
  const usable = !shop || (fit?.fits ?? false)

  function submit(event: FormEvent) {
    event.preventDefault()
    onCreate(shop && fit ? { ...template, definition: answered(fit, answers, company) } : template)
  }

  return (
    <li aria-label={definition.name} className="template-item program">
      <span className="template-text">
        <span className="template-name">
          {definition.name}
          {fit?.fits && <span className="badge badge-good">Encaja con este archivo</span>}
        </span>
        {definition.source_system && <span className="muted small">{definition.source_system}</span>}
      </span>
      {guide && (
        <details open={shop && fit?.fits}>
          <summary>Cómo sacar el archivo{guide.missing.length > 0 && ' y qué no tendrás'}</summary>
          <ol className="small">{guide.steps.map((step) => <li key={step}>{step}</li>)}</ol>
          {guide.missing.length > 0 && (
            <>
              <p className="small">Con este archivo no tendrás:</p>
              <ul className="small">{guide.missing.map((item) => <li key={item}>{item}</li>)}</ul>
            </>
          )}
        </details>
      )}
      {shop && fit && !fit.fits && (
        <span className="muted small">
          No encaja con este archivo: faltan {fit.missing_columns.map((c) => `«${c}»`).join(', ')}.
        </span>
      )}
      {usable && (
        <form onSubmit={submit} className="stack">
          {shop && fit && (
            <Questions fit={fit} answers={answers}
                       onChange={(key, value) => setAnswers((a) => ({ ...a, [key]: value }))} />
          )}
          <div className="row">
            <button type="submit" className="btn btn-secondary btn-sm" disabled={pending}>
              Crear el perfil «{definition.name}»
            </button>
          </div>
        </form>
      )}
    </li>
  )
}

function Questions({ fit: { key, questions }, answers, onChange }: {
  fit: Fit, answers: Record<string, string>, onChange: (key: string, value: string) => void,
}) {
  const select = (name: string, label: string, options: [string, string][]) => (
    <div className="field" key={name}>
      <label htmlFor={`${key}-${name}`}>{label}</label>
      <select id={`${key}-${name}`} required value={answers[name] ?? '?'}
              onChange={(e) => onChange(name, e.target.value)}>
        <option value="?" disabled>Elige…</option>
        {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
      </select>
    </div>
  )
  const input = (name: string, label: string, props: object) => (
    <div className="field">
      <label htmlFor={`${key}-${name}`}>{label}</label>
      <input id={`${key}-${name}`} required value={answers[name] ?? ''}
             onChange={(e) => onChange(name, e.target.value)} {...props} />
    </div>
  )
  return (
    <>
      {questions.currency && input('currency', 'Moneda de los importes',
        { maxLength: 3, pattern: '[A-Za-z]{3}', placeholder: 'EUR', title: 'Tres letras, como EUR' })}
      {questions.tax_rate && input('tax_rate', 'IVA que llevan los importes (%)',
        { type: 'number', min: 0, max: 99.99, step: 'any' })}
      {questions.decimal_separator && select('decimal', 'Cómo se escriben los decimales',
        [[',', 'Con coma: 1.234,50'], ['.', 'Con punto: 1,234.50']])}
      {questions.date_formats.length > 0 && select('date', 'Cómo se escriben las fechas',
        questions.date_formats.map((format) => [format, formatName(format)]))}
      {questions.statuses.map((status) => select(`status:${status}`, `El estado «${status}» es`, STATUSES))}
    </>
  )
}

/** «%d/%m/%Y %H:%M» → «día/mes/año hora». Vacío es ISO 8601. */
function formatName(format: string): string {
  if (!format) return 'año-mes-día'
  return format.replace(/%H:%M(:%S)?/, 'hora').replace(' %z', ' y zona')
    .replace('%d', 'día').replace('%m', 'mes').replace('%Y', 'año')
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
