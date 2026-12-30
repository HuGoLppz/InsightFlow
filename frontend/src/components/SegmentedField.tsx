/** Elegir una opción entre pocas, todas a la vista: «Ver por», «Ordenar por», «Comparar con»… */

import { useId } from 'react'

type Props<Id extends string> = {
  label: string
  options: readonly { id: Id, label: string }[]
  value: Id
  onChange: (id: Id) => void
}

export function SegmentedField<Id extends string>({ label, options, value, onChange }: Props<Id>) {
  const labelId = useId()
  return (
    <div className="field segmented-field">
      <span className="field-label" id={labelId}>{label}</span>
      <div className="segmented" role="group" aria-labelledby={labelId}><Items {...{ options, value, onChange }} /></div>
    </div>
  )
}

/** Lo mismo, sin sitio para el nombre: solo lo oye el lector de pantalla. */
export function Segmented<Id extends string>({ label, ...items }: Props<Id>) {
  return <div className="segmented" role="group" aria-label={label}><Items {...items} /></div>
}

function Items<Id extends string>({ options, value, onChange }: Omit<Props<Id>, 'label'>) {
  return options.map((option) => (
    <button key={option.id} type="button" className="segmented-item" aria-pressed={value === option.id}
            onClick={() => onChange(option.id)}>
      {option.label}
    </button>
  ))
}
