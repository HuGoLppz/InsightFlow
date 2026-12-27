/**
 * Crear un perfil nuevo para el archivo (InsightFlow.md §6.2): cómo leerlo, qué
 * columna es cada dato, formatos, moneda, impuestos, estados y devoluciones.
 *
 * Las reglas de clasificación salen de las respuestas (newProfile.ts: D38, D41 y
 * D42). Antes de guardar hay que probarlo con el archivo, y solo se guarda lo que
 * se ha probado tal cual: así las sugerencias de columnas (D39) se revisan viendo
 * cómo quedan las líneas.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { Company, Inspection, ProfileDefinition } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { NO_ADVANCED } from './advanced'
import { AdvancedSection } from './AdvancedSection'
import { ColumnsSection, CostBasisGroup, Group, Radio, ReviewSuggestions, type Mapping } from './editorParts'
import { FIELDS } from './fields'
import { buildDefinition, problems, STATUS_LABELS, type LineStatus, type RuleOptions } from './newProfile'
import { PreviewPanel } from './PreviewPanel'
import { absentColumns, readingOf, useFileColumns } from './useFileColumns'
import { t } from '../../i18n'

type Props = {
  company: Company
  file: File
  inspection: Inspection
  onSaved: (profileId: string, inspection: Inspection) => void
  onCancel: () => void
}

const dateFormats = (): [value: string, label: string][] => [
  ['', t('Automático: fecha de Excel o 2025-01-31')],
  ['%d/%m/%Y', '31/01/2025'],
  ['%d/%m/%Y %H:%M', '31/01/2025 14:30'],
  ['%m/%d/%Y', '01/31/2025'],
  ['%m/%d/%Y %H:%M', '01/31/2025 14:30'],
  ['%d-%m-%Y', '31-01-2025'],
  ['%d.%m.%Y', '31.01.2025'],
]

export function NewProfileEditor({ company, file, inspection, onSaved, onCancel }: Props) {
  const api = useApi()
  const queryClient = useQueryClient()
  const excel = inspection.format === 'xlsx'
  // Se parte de la lectura detectada y de todas las sugerencias, marcadas (D39).
  const state = useFileColumns(company, file, () => ({ ...inspection.reading }), suggestedMapping)
  const [options, setOptions] = useState<RuleOptions>({
    name: '', timezone: company.timezone, date_format: null, decimal_separator: '.', thousands_separator: null,
    currency: '', tax_mode: 'unknown', default_tax_rate: '', discount_applied: null, discount_basis: 'line',
    cost_basis: null,
    uppercase_product_ref: false, status_values: {}, returns: null, advanced: NO_ADVANCED,
  })
  const set = (change: Partial<RuleOptions>) => setOptions((o) => ({ ...o, ...change }))
  const [reviewed, setReviewed] = useState(false)

  const statusColumn = state.chosen.status
  // Valores distintos de la columna de estado; null si tiene demasiados para traducirlos.
  const statusValues = statusColumn ? (state.read.data?.distinct_values[statusColumn] ?? null) : []
  const blocking = [
    ...state.missing,
    ...(state.absent ? [absentColumns()] : []),
    ...(statusValues === null
      ? [t('La columna «{column}» tiene demasiados valores distintos para ser la de estado.', { column: statusColumn ?? '' })]
      : []),
    ...problems(state.chosen, options, statusValues ?? []),
  ]
  const definition = buildDefinition(state.chosen, readingOf(excel, state.choices), options)
  const definitionKey = JSON.stringify(definition)

  const [triedKey, setTriedKey] = useState<string | null>(null)
  const preview = useMutation({
    mutationFn: (tried: { definition: unknown, key: string }) => api.previewImport(company.id, file, tried.definition),
    onSuccess: (_, tried) => setTriedKey(tried.key),
  })
  const tried = preview.isSuccess && triedKey === definitionKey
  const canTry = state.loaded && blocking.length === 0
  const canSave = canTry && tried && (!state.pendingSuggestions || reviewed)

  // Guardar son dos pasos. Si falla el segundo, el perfil ya existe: al reintentar no se crea
  // otro con el mismo nombre.
  const [saved, setSaved] = useState<{ id: string, key: string } | null>(null)
  const save = useMutation({
    mutationFn: async () => {
      const sent = definition as unknown as ProfileDefinition
      let id = saved?.id
      if (id === undefined) id = (await api.createProfile(company.id, sent)).id
      else if (saved?.key !== definitionKey) await api.updateProfile(company.id, id, sent)
      setSaved({ id, key: definitionKey })
      void queryClient.invalidateQueries({ queryKey: ['profiles', company.id] })
      return { id, inspection: await api.inspectImport(company.id, file) }
    },
    onSuccess: (result) => onSaved(result.id, result.inspection),
  })

  const sample = (field: string) => {
    const column = state.chosen[field]
    const data = state.read.data
    if (!column || !data) return null
    const index = data.columns.indexOf(column)
    const values = data.sample_rows.map((row) => row[index]).filter((v) => v).slice(0, 2)
    return values.length ? t('En el archivo: {values}', { values: values.join(', ') }) : null
  }

  return (
    <div className="card stack">
      <div className="row step-head">
        <div>
          <h2>{t('Crear un perfil nuevo')}</h2>
          <p className="muted">
            {t('El perfil dice cómo leer este archivo y los siguientes del mismo origen. Pruébalo con el archivo antes de guardarlo.')}
          </p>
        </div>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onCancel}>{t('Volver a los perfiles')}</button>
      </div>
      <form className="stack" onSubmit={(e) => { e.preventDefault(); if (canSave) save.mutate() }}>
        <div className="field">
          <label htmlFor="profile-name">{t('Nombre del perfil')}</label>
          <input id="profile-name" className="input" value={options.name}
                 onChange={(e) => set({ name: e.target.value })} />
          <span className="field-hint">{t('Por ejemplo, el programa o la tienda de la que sale el archivo.')}</span>
        </div>

        <ColumnsSection state={state} excel={excel} sheets={inspection.sheets} />

        <Group legend={t('Fechas, números y moneda')}>
          <div className="reading-grid">
            <div className="field">
              <label htmlFor="profile-date-format">{t('Formato de las fechas')}</label>
              <select id="profile-date-format" className="select" value={options.date_format ?? ''}
                      onChange={(e) => set({ date_format: e.target.value || null })}>
                {dateFormats().map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
              {sample('transaction_date') && <span className="field-hint">{sample('transaction_date')}</span>}
            </div>
            <div className="field">
              <label htmlFor="profile-timezone">{t('Zona horaria de las fechas')}</label>
              <input id="profile-timezone" className="input" value={options.timezone}
                     onChange={(e) => set({ timezone: e.target.value })} />
            </div>
            <div className="field">
              <label htmlFor="profile-decimal">{t('Separador decimal')}</label>
              <select id="profile-decimal" className="select" value={options.decimal_separator}
                      onChange={(e) => set({ decimal_separator: e.target.value as RuleOptions['decimal_separator'] })}>
                <option value=".">{t('Punto: 1234.50')}</option>
                <option value=",">{t('Coma: 1234,50')}</option>
              </select>
              {sample('amount') && <span className="field-hint">{sample('amount')}</span>}
            </div>
            <div className="field">
              <label htmlFor="profile-thousands">{t('Separador de miles')}</label>
              <select id="profile-thousands" className="select" value={options.thousands_separator ?? ''}
                      onChange={(e) => set({
                        thousands_separator: (e.target.value || null) as RuleOptions['thousands_separator'],
                      })}>
                <option value="">{t('Ninguno: 1234')}</option>
                <option value=".">{t('Punto: 1.234')}</option>
                <option value=",">{t('Coma: 1,234')}</option>
                <option value=" ">{t('Espacio: 1 234')}</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="profile-currency">{t('Moneda de las líneas (código, como EUR)')}</label>
              <input id="profile-currency" className="input" maxLength={3} value={options.currency}
                     onChange={(e) => set({ currency: e.target.value })} />
              {state.chosen.currency
                && <span className="field-hint">{t('Solo para las líneas sin moneda en su columna.')}</span>}
            </div>
          </div>
          <label className="check">
            <input type="checkbox" checked={options.uppercase_product_ref}
                   onChange={(e) => set({ uppercase_product_ref: e.target.checked })} />
            <span>{t('Pasar las referencias de producto a mayúsculas (así «a100» y «A100» son el mismo producto)')}</span>
          </label>
        </Group>

        {statusColumn && statusValues && statusValues.length > 0 && (
          <Group legend={t('Qué significa cada estado de la columna «{column}»', { column: statusColumn })}>
            <p className="muted small">
              {t('Un pedido pendiente aún no cuenta como venta.')}
              {state.read.data?.scan_complete === false && t(' Son los valores de las primeras filas: si aparece otro, la carga lo dirá.')}
            </p>
            <div className="reading-grid">
              {statusValues.map((value) => (
                <div key={value} className="field">
                  <label htmlFor={`status-${value}`}>{t('Estado «{value}»', { value })}</label>
                  <select id={`status-${value}`} className="select" value={options.status_values[value] ?? ''}
                          onChange={(e) => set({
                            status_values: { ...options.status_values, [value]: e.target.value as LineStatus | '' },
                          })}>
                    <option value="">{t('Elige…')}</option>
                    {Object.entries(STATUS_LABELS).map(([status, label]) => (
                      <option key={status} value={status}>{label}</option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </Group>
        )}

        <Group legend={t('¿Cómo indica el archivo las devoluciones?')}>
          <Radio name="returns" checked={options.returns === 'negative'} onChange={() => set({ returns: 'negative' })}>
            {t('Con la cantidad o el importe en negativo')}
          </Radio>
          <Radio name="returns" checked={options.returns === 'status'} onChange={() => set({ returns: 'status' })}>
            {t('Con un estado, como «Devuelto»')}
          </Radio>
          <Radio name="returns" checked={options.returns === 'none'} onChange={() => set({ returns: 'none' })}>
            {t('El archivo no tiene devoluciones')}
            <span className="muted small">{' '}{t('(una línea en negativo se importará como «otra», con un aviso)')}</span>
          </Radio>
        </Group>

        <Group legend={t('¿Los importes incluyen impuestos?')}>
          <Radio name="tax" checked={options.tax_mode === 'excluded'} onChange={() => set({ tax_mode: 'excluded' })}>
            {t('No, son sin impuestos')}
          </Radio>
          <Radio name="tax" checked={options.tax_mode === 'included'} onChange={() => set({ tax_mode: 'included' })}>
            {t('Sí, incluyen impuestos')}
          </Radio>
          <Radio name="tax" checked={options.tax_mode === 'unknown'} onChange={() => set({ tax_mode: 'unknown' })}>
            {t('No se sabe')}
          </Radio>
          {options.tax_mode === 'included' && (
            <div className="field">
              <label htmlFor="profile-tax-rate">{t('Tipo de impuesto predeterminado (%)')}</label>
              <input id="profile-tax-rate" className="input" inputMode="decimal" value={options.default_tax_rate}
                     onChange={(e) => set({ default_tax_rate: e.target.value })} />
              <span className="field-hint">{t('Para las líneas sin columna de impuesto. Las ventas se guardan sin impuestos.')}</span>
            </div>
          )}
        </Group>

        {state.chosen.discount_amount && (
          <Group legend={t('¿El importe ya tiene el descuento restado?')}>
            <Radio name="discount" checked={options.discount_applied === true}
                   onChange={() => set({ discount_applied: true })}>
              {t('Sí, ya está restado')}
            </Radio>
            <Radio name="discount" checked={options.discount_applied === false}
                   onChange={() => set({ discount_applied: false })}>
              {t('No, hay que restarlo')}
            </Radio>
            <div className="field">
              <label htmlFor="profile-discount-basis">{t('El descuento es')}</label>
              <select id="profile-discount-basis" className="select" value={options.discount_basis}
                      onChange={(e) => set({ discount_basis: e.target.value as RuleOptions['discount_basis'] })}>
                <option value="line">{t('De toda la línea')}</option>
                <option value="unit">{t('Por unidad')}</option>
              </select>
            </div>
          </Group>
        )}

        {state.chosen.cost_amount && (
          <CostBasisGroup value={options.cost_basis} onChange={(cost_basis) => set({ cost_basis })} />
        )}

        <AdvancedSection columns={state.chosen} value={options.advanced}
                         onChange={(advanced) => set({ advanced })} />

        {state.loaded && blocking.length > 0 && (
          <ul className="notice missing-list" aria-label={t('Falta para probarlo')}>
            {blocking.map((message) => <li key={message}>{message}</li>)}
          </ul>
        )}
        {state.pendingSuggestions && <ReviewSuggestions checked={reviewed} onChange={setReviewed} />}
        {preview.isSuccess && !tried && (
          <p className="notice">{t('Has cambiado el perfil después de probarlo: vuelve a probarlo.')}</p>
        )}
        <div className="row">
          <button type="button" className="btn btn-secondary" disabled={!canTry || preview.isPending}
                  onClick={() => preview.mutate({ definition, key: definitionKey })}>
            {t('Probar con el archivo')}
          </button>
          <button type="submit" className="btn btn-primary" disabled={!canSave || save.isPending}>
            {t('Guardar el perfil')}
          </button>
          {(save.isPending || preview.isPending) && (
            <span className="muted">{save.isPending ? t('Guardando…') : t('Probando…')}</span>
          )}
        </div>
        <ErrorMessage error={preview.error} />
        {preview.data && <PreviewPanel preview={preview.data} timeZone={options.timezone || company.timezone} />}
        <ErrorMessage error={save.error} />
        {save.isError && saved?.key === definitionKey && (
          <p className="notice">
            {t('El perfil ya está guardado, pero falta volver a leer el archivo con él: pulsa «Guardar el perfil» otra vez.')}
          </p>
        )}
      </form>
    </div>
  )
}

/** Todas las sugerencias de D39, marcadas como tales. */
function suggestedMapping(inspection: Inspection): Mapping {
  const mapping: Mapping = {}
  for (const field of FIELDS) {
    const suggestion = inspection.suggestions[field] ?? null
    mapping[field] = { column: suggestion, suggested: suggestion !== null }
  }
  return mapping
}
