/**
 * Subir un archivo de existencias (D102): elegirlo, decir qué columna es cada cosa, revisar
 * cómo se ha leído y guardar la foto. Nada se guarda hasta el último paso.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useId, useState } from 'react'
import { useApi } from '../../api/context'
import type { StockOptions } from '../../api/client'
import type { Company, StockInspection, StockPreview } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { asSentence, formatAmount, formatInteger, formatQuantity } from '../../format'
import { options, t, tx } from '../../i18n'

const FIELDS = options([
  { id: 'product_ref', label: 'Código de producto', required: true },
  { id: 'quantity', label: 'Cantidad', required: true },
  { id: 'unit_cost', label: 'Coste por unidad (opcional)', required: false },
  { id: 'product_name', label: 'Nombre (opcional)', required: false },
  { id: 'store', label: 'Tienda (opcional)', required: false },
], 'label')

type Chosen = {
  columns: Record<string, string>
  decimal: ',' | '.'
  currency: string
  date: string
}

export function StockUpload({ company, onSaved }: { company: Company, onSaved: () => void }) {
  const api = useApi()
  const client = useQueryClient()
  const id = useId()
  const [file, setFile] = useState<File | null>(null)
  const [chosen, setChosen] = useState<Chosen | null>(null)

  const inspect = useMutation({
    mutationFn: (picked: File) => api.inspectStock(company.id, picked),
    onSuccess: (found) => setChosen({
      columns: found.suggestions, decimal: found.decimal_separator,
      currency: found.default_currency, date: found.today,
    }),
  })
  const preview = useMutation({
    mutationFn: ({ picked, options }: { picked: File, options: StockOptions }) =>
      api.previewStock(company.id, picked, options),
  })
  const save = useMutation({
    mutationFn: ({ picked, options, date }: { picked: File, options: StockOptions, date: string }) =>
      api.saveStock(company.id, picked, options, date),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ['stock', company.id] })
      onSaved()
    },
  })

  function choose(picked: File | null) {
    setFile(picked)
    setChosen(null)
    preview.reset()
    save.reset()
    if (picked) inspect.mutate(picked)
  }

  function change(next: Partial<Chosen>) {
    setChosen((old) => old && { ...old, ...next })
    preview.reset()
    save.reset()
  }

  function uploadOptions(found: StockInspection, now: Chosen): StockOptions {
    return {
      columns: Object.fromEntries(Object.entries(now.columns).filter(([, column]) => column)),
      encoding: found.encoding, csv_delimiter: found.csv_delimiter, skip_rows: found.skip_rows,
      sheet_name: found.sheet_name, decimal_separator: now.decimal, currency: now.currency,
    }
  }

  const found = inspect.data
  const ready = chosen !== null && FIELDS.every((f) => !f.required || chosen.columns[f.id])

  return (
    <section aria-labelledby={`${id}-title`} className="card stack stock-upload">
      <h2 id={`${id}-title`} className="card-title">{t('Subir un archivo de existencias')}</h2>
      <p className="muted">
        {tx('Un CSV o un Excel con una fila por producto: su código, el mismo que en las ventas, y la cantidad que hay. Si los tienes, también el coste por unidad, el nombre y la tienda. <a>Descargar un archivo de muestra</a>.',
            { a: (text) => <a href="/existencias-de-muestra.csv" download>{text}</a> })}
      </p>
      <div className="field">
        <label htmlFor={`${id}-file`}>{t('Archivo de existencias')}</label>
        <input id={`${id}-file`} type="file" className="input" accept=".csv,.xlsx"
               onChange={(e) => choose(e.target.files?.[0] ?? null)} />
      </div>
      {inspect.isPending && <p className="muted">{t('Leyendo el archivo…')}</p>}
      <ErrorMessage error={inspect.error} />

      {file && found && chosen && (
        <>
          {found.remembered && <p className="muted small">{t('Se proponen las columnas de la última vez.')}</p>}
          <div className="stock-fields">
            {FIELDS.map((f) => (
              <div key={f.id} className="field">
                <label htmlFor={`${id}-${f.id}`}>{f.label}</label>
                <select id={`${id}-${f.id}`} className="select" value={chosen.columns[f.id] ?? ''}
                        onChange={(e) => change({ columns: { ...chosen.columns, [f.id]: e.target.value } })}>
                  <option value="">{f.required ? t('Elige una columna') : t('No viene')}</option>
                  {found.columns.map((column) => <option key={column} value={column}>{column}</option>)}
                </select>
              </div>
            ))}
            <div className="field">
              <label htmlFor={`${id}-numbers`}>{t('Cómo vienen los números')}</label>
              <select id={`${id}-numbers`} className="select" value={chosen.decimal}
                      onChange={(e) => change({ decimal: e.target.value as ',' | '.' })}>
                <option value=",">{t('1.234,56 (coma para los decimales)')}</option>
                <option value=".">{t('1,234.56 (punto para los decimales)')}</option>
              </select>
            </div>
            {chosen.columns.unit_cost && (
              <div className="field">
                <label htmlFor={`${id}-currency`}>{t('Moneda del coste (tres letras)')}</label>
                <input id={`${id}-currency`} className="input" maxLength={3} value={chosen.currency}
                       onChange={(e) => change({ currency: e.target.value.toUpperCase() })} />
              </div>
            )}
            <div className="field">
              <label htmlFor={`${id}-date`}>{t('Fecha de la foto')}</label>
              <input id={`${id}-date`} type="date" className="input" max={found.today} value={chosen.date}
                     onChange={(e) => change({ date: e.target.value })} />
              <p className="field-hint">{t('El día en que contaste las existencias.')}</p>
            </div>
          </div>
          <div>
            <button type="button" className="btn btn-secondary" disabled={!ready || preview.isPending}
                    onClick={() => preview.mutate({ picked: file, options: uploadOptions(found, chosen) })}>
              {preview.isPending ? t('Revisando…') : t('Revisar')}
            </button>
          </div>
          <ErrorMessage error={preview.error} />
          {preview.data && (
            <>
              <Review preview={preview.data} currency={chosen.currency} />
              <div>
                <button type="button" className="btn btn-primary" disabled={!chosen.date || save.isPending}
                        onClick={() => save.mutate({ picked: file, options: uploadOptions(found, chosen), date: chosen.date })}>
                  {save.isPending ? t('Guardando…') : t('Guardar la foto')}
                </button>
              </div>
              <ErrorMessage error={save.error} />
            </>
          )}
        </>
      )}
    </section>
  )
}

function Review({ preview, currency }: { preview: StockPreview, currency: string }) {
  return (
    <div className="stack-sm" role="status">
      <p>
        {t('Filas leídas: {rows}.', { rows: formatInteger(preview.rows) })}{' '}
        {t('Productos: {products}.', { products: formatInteger(preview.products) })}
        {' '}{t('Filas con errores, que no se guardan: {rows}.', { rows: formatInteger(preview.rows_with_errors) })}
      </p>
      {preview.repeated_rows > 0 && (
        <p>{t('Filas de un producto repetido, cuyas cantidades se suman: {rows}.', { rows: formatInteger(preview.repeated_rows) })}</p>
      )}
      {preview.negative_products > 0 && (
        <p>{t('Productos con cantidad negativa, que no cuentan en el valor: {products}.', { products: formatInteger(preview.negative_products) })}</p>
      )}
      {preview.issues.length > 0 && (
        <ul className="stock-issues">
          {preview.issues.map((issue) => (
            <li key={`${issue.row}-${issue.column}`}>
              {t('Fila {row}, «{column}»: {message}',
                 { row: formatInteger(issue.row), column: issue.column, message: asSentence(issue.message) })}
            </li>
          ))}
        </ul>
      )}
      <div className="table-wrap">
        <table className="table table-records">
          <caption>{t('Los primeros productos, como se han leído')}</caption>
          <thead>
            <tr>
              <th scope="col">{t('Producto')}</th>
              <th scope="col">{t('Tienda')}</th>
              <th scope="col" className="num">{t('Cantidad')}</th>
              <th scope="col" className="num">{t('Coste por unidad')}</th>
            </tr>
          </thead>
          <tbody>
            {preview.items.map((item) => (
              <tr key={`${item.store}-${item.product_ref}`}>
                <th scope="row" className="cell-title">{item.product_name ?? item.product_ref}
                  <span className="muted small"> {item.product_ref}</span></th>
                <td data-label={t('Tienda')}>{item.store ?? t('Sin tienda')}</td>
                <td className="num cell-main" data-label={t('Cantidad')}>{formatQuantity(item.quantity)}</td>
                <td className="num" data-label={t('Coste por unidad')}>
                  {item.unit_cost === null ? t('No viene') : formatAmount(item.unit_cost, currency.length === 3 ? currency : undefined)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
