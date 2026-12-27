/** Piezas comunes de los editores de perfiles: lectura del archivo y columnas. */

import type { ReactNode } from 'react'
import type { InspectChoices } from '../../api/client'
import type { Inspection } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { DELIMITERS, ENCODINGS, FIELD_GROUPS, fieldLabel } from './fields'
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

export function ColumnTable({ title, fields, inspection, mapping, profileColumns, onChoose }: {
  title: string, fields: [string, string][], inspection: Inspection, mapping: Mapping,
  profileColumns: Record<string, string>, onChoose: (field: string, column: string) => void,
}) {
  const { columns } = inspection
  return (
    <div className="table-wrap">
      <table className="table table-records column-table">
        <caption>{title}</caption>
        <thead>
          <tr>
            <th scope="col">{t('Dato')}</th>
            <th scope="col">{t('Columna del archivo')}</th>
            <th scope="col">{t('En el archivo')}</th>
          </tr>
        </thead>
        <tbody>
          {fields.map(([field, label]) => {
            const { column, suggested } = mapping[field]
            const inFile = column !== null && columns.includes(column)
            const previous = profileColumns[field]
            const notes: string[] = []
            if (previous && !columns.includes(previous)) {
              notes.push(t('El perfil usaba «{column}», que no está en este archivo.', { column: previous }))
            }
            if (column && column !== previous && !inFile) notes.push(t('La columna «{column}» no está en este archivo.', { column }))
            return (
              <tr key={field}>
                <th scope="row" className="cell-title"><label htmlFor={`column-${field}`}>{label}</label></th>
                <td className="cell-wide">
                  <span className="column-choice">
                    <select id={`column-${field}`} className="select" value={inFile ? column : ''}
                            onChange={(e) => onChoose(field, e.target.value)}>
                      <option value="">{t('Sin asignar')}</option>
                      {columns.map((c) => <option key={c} value={c}>{c}</option>)}
                    </select>
                    {suggested && inFile && <span className="tag tag-suggested">{t('Sugerida')}</span>}
                  </span>
                </td>
                <td className="small cell-wide">
                  {inFile && <span className="muted">{examples(inspection, column)}</span>}
                  {notes.map((note) => <span key={note} className="column-note">{note}</span>)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

/** «Ejemplos: Ana, Luis»: hasta tres valores distintos de las filas de muestra. */
function examples(inspection: Inspection, column: string): string {
  const index = inspection.columns.indexOf(column)
  const values = [...new Set(inspection.sample_rows.map((row) => row[index]).filter((v) => v))].slice(0, 3)
  return values.length ? t('Ejemplos: {values}', { values: values.join(', ') }) : t('Vacía en las primeras filas')
}

/** Lectura del archivo y tablas de columnas, con los avisos de columnas que ya no están. */
export function ColumnsSection({ state, excel, sheets, profileColumns = {} }: {
  state: ReturnType<typeof useFileColumns>, excel: boolean, sheets: string[],
  /** Las columnas que usaba el perfil, para avisar de las que ya no están. */
  profileColumns?: Record<string, string>,
}) {
  const { read, mapping } = state
  return (
    <>
      <fieldset className="reading">
        <legend className="field-label">{t('Cómo leer el archivo')}</legend>
        <ReadingControls excel={excel} sheets={sheets} choices={state.choices} onChange={state.changeChoices} />
      </fieldset>
      {read.isFetching && <p className="muted">{t('Leyendo el archivo…')}</p>}
      <ErrorMessage error={read.error} />
      {read.data && mapping && FIELD_GROUPS.map((group) => (
        <ColumnTable key={group.title} title={group.title} fields={group.fields.map((field) => [field, fieldLabel(field)])} inspection={read.data}
                     mapping={mapping} profileColumns={profileColumns} onChoose={state.choose} />
      ))}
      {mapping?.customer_email?.column && (
        <p className="notice">
          {t('El correo de tus clientes es un dato personal. Solo se guarda para que el propietario y los administradores descarguen listas para su programa de correo, y se borra al revertir la carga. Si no lo vas a usar, déjalo sin asignar.')}
        </p>
      )}
      {state.absent && <p className="notice">{absentColumns()}</p>}
    </>
  )
}

/** Una pregunta del editor, con sus respuestas. */
export function Group({ legend, children }: { legend: string, children: ReactNode }) {
  return (
    <fieldset className="option-group stack">
      <legend className="field-label">{legend}</legend>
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
