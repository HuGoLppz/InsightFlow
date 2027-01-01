/** Piezas comunes de los editores de perfiles: lectura del archivo y columnas. */

import { useState, type ReactNode } from 'react'
import type { InspectChoices } from '../../api/client'
import type { Inspection } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { DELIMITERS, ENCODINGS, FIELD_GROUPS, FIELDS, fieldLabel } from './fields'
import type { CostBasis } from './newProfile'
import { absentColumns, type useFileColumns } from './useFileColumns'
import { t } from '../../i18n'

/** Por campo, la columna elegida (puede no estar en el archivo) y si es una sugerencia sin revisar. */
export type Mapping = Record<string, { column: string | null, suggested: boolean }>

export function ReadingControls({ excel, sheets, choices, onChange }: {
  excel: boolean, sheets: string[], choices: InspectChoices, onChange: (change: InspectChoices) => void,
}) {
  const encodings = ENCODINGS.some(([value]) => value === choices.encoding)
    ? ENCODINGS
    : [...ENCODINGS, [choices.encoding ?? '', choices.encoding ?? ''] as [string, string]]
  return (
    <div className="reading-grid">
      {excel
        ? (
          <div className="field">
            <label htmlFor="reading-sheet">{t('Hoja')}</label>
            <select id="reading-sheet" className="select" value={choices.sheet_name ?? ''}
                    onChange={(e) => onChange({ sheet_name: e.target.value })}>
              {sheets.map((sheet) => <option key={sheet} value={sheet}>{sheet}</option>)}
            </select>
          </div>
        )
        : (
          <>
            <div className="field">
              <label htmlFor="reading-encoding">{t('Codificación')}</label>
              <select id="reading-encoding" className="select" value={choices.encoding ?? ''}
                      onChange={(e) => onChange({ encoding: e.target.value })}>
                {encodings.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="reading-delimiter">{t('Separador')}</label>
              <select id="reading-delimiter" className="select" value={choices.csv_delimiter ?? ''}
                      onChange={(e) => onChange({ csv_delimiter: e.target.value })}>
                {Object.entries(DELIMITERS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </div>
          </>
        )}
      <div className="field">
        <label htmlFor="reading-skip">{t('Filas antes de la cabecera')}</label>
        <input id="reading-skip" type="number" min={0} max={1000} className="input"
               value={choices.skip_rows ?? 0}
               onChange={(e) => {
                 const rows = Number.parseInt(e.target.value, 10)
                 if (Number.isInteger(rows) && rows >= 0 && rows <= 1000) onChange({ skip_rows: rows })
               }} />
      </div>
    </div>
  )
}

/**
 * Las columnas del archivo, en su orden, con unos ejemplos y qué dato es cada una. Una columna
 * que vale para dos datos sale dos veces.
 */
function ColumnTable({ inspection, mapping, profileColumns, onAssign }: {
  inspection: Inspection, mapping: Mapping, profileColumns: Record<string, string>,
  onAssign: (column: string, previous: string, field: string) => void,
}) {
  const rows = inspection.columns.flatMap((column) => {
    const fields = FIELDS.filter((field) => mapping[field].column === column)
    return (fields.length > 0 ? fields : ['']).map((field, position) => ({ column, field, position }))
  })
  return (
    <div className="table-wrap">
      <table className="table table-records column-table">
        <caption className="visually-hidden">{t('Columnas del archivo')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('Columna')}</th>
            <th scope="col">{t('Ejemplos')}</th>
            <th scope="col">{t('Qué es@@una columna')}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ column, field, position }) => {
            const id = `column-${inspection.columns.indexOf(column)}-${position}`
            const before = field ? profileColumns[field] : undefined
            return (
              <tr key={id} className={field ? undefined : 'column-unused'}>
                <th scope="row" className="cell-title"><label htmlFor={id}>{column}</label></th>
                <td className="cell-wide muted">{examples(inspection, column)}</td>
                <td className="cell-wide">
                  <span className="column-choice">
                    <FieldSelect id={id} value={field} onChange={(next) => onAssign(column, field, next)} />
                    {field && mapping[field].suggested && <span className="tag tag-suggested">{t('Sugerida')}</span>}
                  </span>
                  {before && !inspection.columns.includes(before) && (
                    <span className="column-note small">
                      {t('El perfil usaba «{column}», que no está en este archivo.', { column: before })}
                    </span>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function FieldSelect({ id, value, onChange }: { id: string, value: string, onChange: (field: string) => void }) {
  return (
    <select id={id} className="select" value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{t('No se usa')}</option>
      {FIELD_GROUPS.map((group) => (
        <optgroup key={group.fields[0]} label={group.title}>
          {group.fields.map((field) => <option key={field} value={field}>{fieldLabel(field)}</option>)}
        </optgroup>
      ))}
    </select>
  )
}

/** Para un archivo con solo el nombre del producto, por ejemplo, que también es su referencia. */
function SecondUse({ columns, onAssign }: {
  columns: string[], onAssign: (column: string, previous: string, field: string) => void,
}) {
  const [column, setColumn] = useState('')
  const [field, setField] = useState('')
  return (
    <details className="disclosure">
      <summary>{t('¿Una columna vale para dos datos?')}</summary>
      <div className="stack-sm">
        <p className="muted">{t('Por ejemplo, si el nombre del producto es también su referencia.')}</p>
        <div className="reading-grid">
          <div className="field">
            <label htmlFor="second-column">{t('La columna')}</label>
            <select id="second-column" className="select" value={column} onChange={(e) => setColumn(e.target.value)}>
              <option value="">{t('Elige…')}</option>
              {columns.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="second-field">{t('es también')}</label>
            <FieldSelect id="second-field" value={field} onChange={setField} />
          </div>
        </div>
        <div>
          <button type="button" className="btn btn-secondary" disabled={!column || !field}
                  onClick={() => { onAssign(column, '', field); setColumn(''); setField('') }}>
            {t('Añadir')}
          </button>
        </div>
      </div>
    </details>
  )
}

/** «Ana, Luis»: hasta tres valores distintos de las filas de muestra. */
function examples(inspection: Inspection, column: string): string {
  const index = inspection.columns.indexOf(column)
  const values = [...new Set(inspection.sample_rows.map((row) => row[index]).filter((v) => v))].slice(0, 3)
  return values.length ? values.join(' · ') : t('Vacía en las primeras filas')
}

/** Qué es cada columna y, plegado, cómo se lee el archivo, con los avisos de las que ya no están. */
export function ColumnsSection({ state, excel, sheets, profileColumns = {}, children }: {
  state: ReturnType<typeof useFileColumns>, excel: boolean, sheets: string[],
  /** Las columnas que usaba el perfil, para avisar de las que ya no están. */
  profileColumns?: Record<string, string>,
  /** Más opciones de lectura, detrás de las del archivo. */
  children?: ReactNode,
}) {
  const { read, mapping } = state
  // Con una sola columna, casi seguro que el separador no es ese.
  const suspicious = read.isError || (read.data !== undefined && read.data.columns.length < 2)
  const absent = read.data && mapping
    ? FIELDS.filter((field) => mapping[field].column !== null && !read.data.columns.includes(mapping[field].column!))
    : []
  return (
    <>
      <ErrorMessage error={read.error} />
      {read.data && mapping && (
        <>
          <ColumnTable inspection={read.data} mapping={mapping} profileColumns={profileColumns} onAssign={state.assign} />
          {absent.length > 0 && (
            <div className="notice stack-sm">
              <p>{absentColumns()}</p>
              <ul className="absent-columns">
                {absent.map((field) => (
                  <li key={field}>
                    <span>{t('{field}: la columna «{column}» no está en este archivo.', { field: fieldLabel(field), column: mapping[field].column! })}</span>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => state.assign('', field, '')}>
                      {t('Quitar {field}', { field: fieldLabel(field) })}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {mapping.customer_email.column && (
            <p className="notice">
              {t('El correo de tus clientes es un dato personal. Solo se guarda para que el propietario y los administradores descarguen listas para su programa de correo, y se borra al revertir la carga. Si no lo vas a usar, elige «No se usa».')}
            </p>
          )}
          {mapping.customer_name.column && (
            <p className="notice">
              {t('El nombre de tus clientes es un dato personal. Solo se guarda para enseñarlo junto a su código a quien puede entrar en esta empresa, y se borra al revertir la carga. Si no lo vas a usar, elige «No se usa».')}
            </p>
          )}
          <SecondUse columns={read.data.columns} onAssign={state.assign} />
        </>
      )}
      <details className="disclosure" open={suspicious || undefined}>
        <summary>{t('Cómo se lee el archivo')}</summary>
        <div className="stack">
          <ReadingControls excel={excel} sheets={sheets} choices={state.choices} onChange={state.changeChoices} />
          {children}
        </div>
      </details>
      {read.isFetching && <p className="muted" role="status">{t('Leyendo el archivo…')}</p>}
    </>
  )
}

/** Una pregunta del editor, con sus respuestas. */
export function Group({ legend, children }: { legend: string, children: ReactNode }) {
  return (
    <fieldset className="option-group">
      <legend>{legend}</legend>
      {children}
    </fieldset>
  )
}

export function Radio({ name, checked, onChange, children }: {
  name: string, checked: boolean, onChange: () => void, children: ReactNode,
}) {
  return (
    <label className="check">
      <input type="radio" name={name} checked={checked} onChange={onChange} />
      <span>{children}</span>
    </label>
  )
}

/** Cómo viene el coste (D79). Solo si se ha asignado su columna, y sin nada marcado de entrada. */
export function CostBasisGroup({ value, onChange }: {
  value: CostBasis | null, onChange: (value: CostBasis) => void,
}) {
  return (
    <Group legend={t('¿El coste es de una unidad o de toda la línea?')}>
      <Radio name="cost" checked={value === 'unit'} onChange={() => onChange('unit')}>
        {t('De una unidad')}
        <span className="muted small">{' '}{t('(se multiplica por la cantidad)')}</span>
      </Radio>
      <Radio name="cost" checked={value === 'line'} onChange={() => onChange('line')}>
        {t('De toda la línea')}
      </Radio>
      <p className="muted small">
        {t('Tiene que ser lo que te costó a ti, sin impuestos. Si una línea no lo trae, se importa igual, pero no cuenta en el margen.')}
      </p>
    </Group>
  )
}

/** Casilla para dar por revisadas las columnas sugeridas por su nombre (D39). */
export function ReviewSuggestions({ checked, onChange }: { checked: boolean, onChange: (checked: boolean) => void }) {
  return (
    <label className="check">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span>{t('He revisado las columnas sugeridas por su nombre (marcadas como «Sugerida»).')}</span>
    </label>
  )
}
