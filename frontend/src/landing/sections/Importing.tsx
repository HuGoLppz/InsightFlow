/**
 * De las columnas de cada archivo a los campos de InsightFlow: la idea del producto y la del
 * logo, «Confluencia». Se cambia de archivo y los campos no se mueven.
 */

import { useState } from 'react'
import { SegmentedField } from '../../components/SegmentedField'
import { fields, importing, sampleFiles, type FieldId } from '../content'
import './Importing.css'
import { t } from '../../i18n'

/** El centro de una fila, en % del alto: las dos listas reparten sus filas por igual. */
const middle = (index: number, total: number) => ((index + 0.5) / total) * 100
const fieldAt = (id: FieldId) => fields.findIndex((field) => field.id === id)

export function Importing() {
  const [fileId, setFileId] = useState(sampleFiles[0].id)
  const { columns } = sampleFiles.find((file) => file.id === fileId)!

  return (
    <section id="importar" className="lp-section lp-section-sunken" aria-labelledby="importar-title">
      <div className="lp-wrap">
        <div className="import-head">
          <h2 id="importar-title">{importing.title}</h2>
          <div className="lp-head">
            <p className="lp-lead">{importing.lead}</p>
            <SegmentedField label={importing.pickLabel} value={fileId} onChange={setFileId} options={sampleFiles} />
          </div>
        </div>

        <div className="flow">
          <p className="flow-label" id="flow-from">{importing.fromLabel}</p>
          <p className="flow-label flow-label-to" id="flow-to">{importing.toLabel}</p>
          <ul className="flow-from" aria-labelledby="flow-from">
            {columns.map(({ name, to }) => (
              <li key={name}>
                {name}
                <span className="visually-hidden">
                  {' '}{to.length === 1
                    ? t('pasa a {field}', { field: fields[fieldAt(to[0])].label })
                    : t('pasa a {first} y {second}', { first: fields[fieldAt(to[0])].label, second: fields[fieldAt(to[1])].label })}
                </span>
              </li>
            ))}
          </ul>
          <svg key={fileId} className="flow-streams" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            {columns.flatMap(({ name, to }, index) => to.map((id) => {
              const from = middle(index, columns.length)
              const end = middle(fieldAt(id), fields.length)
              return <path key={name + id} d={`M0 ${from}C55 ${from} 45 ${end} 100 ${end}`} />
            }))}
          </svg>
          <ul className="flow-to" aria-labelledby="flow-to">
            {fields.map(({ id, label, use }) => <li key={id}><strong>{label}</strong><span>{use}</span></li>)}
          </ul>
        </div>

        <ol className="lp-steps">
          {importing.steps.map(({ title, text }) => <li key={title}><h3>{title}</h3><p>{text}</p></li>)}
        </ol>
      </div>
    </section>
  )
}
