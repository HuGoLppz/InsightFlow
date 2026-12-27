/** Un texto para copiar: al entrar en él se selecciona entero. */

import { useId } from 'react'

export function CopyField({ label, value }: { label: string, value: string }) {
  const id = useId()
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input id={id} className="input" readOnly value={value} onFocus={(e) => e.target.select()} />
    </div>
  )
}
