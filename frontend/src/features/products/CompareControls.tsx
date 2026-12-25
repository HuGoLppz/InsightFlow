/** Elegir filas de una tabla para compararlas (D54). */

import { MAX_COMPARED, type Compared } from './useCompared'

const TEXTS = {
  producto: {
    none: `Marca de 2 a ${MAX_COMPARED} productos en «Comparar» para verlos juntos.`,
    one: 'Marca otro producto para comparar.',
  },
  categoría: {
    none: `Marca de 2 a ${MAX_COMPARED} categorías en «Comparar» para verlas juntas.`,
    one: 'Marca otra categoría para comparar.',
  },
}

export function CompareCell({ compared, id, label }: { compared: Compared, id: string, label: string }) {
  const checked = compared.has(id)
  return (
    <td className="compare-cell cell-lead">
      {/* El `label` agranda lo que responde al dedo; el nombre lo da `aria-label`. */}
      <label className="compare-box">
        <input type="checkbox" aria-label={`Comparar ${label}`} checked={checked}
               disabled={!checked && compared.full} onChange={() => compared.toggle(id)} />
      </label>
    </td>
  )
}

/** Cuántos hay elegidos y qué falta para comparar. `one`: «producto» o «categoría». */
export function CompareStatus({ compared, one }: { compared: Compared, one: keyof typeof TEXTS }) {
  const count = compared.items.length
  return (
    <div className="row compare-status">
      <span className="muted small" role="status">
        {count === 0 && TEXTS[one].none}
        {count === 1 && TEXTS[one].one}
        {count > 1 && `Comparando ${count} de un máximo de ${MAX_COMPARED}.`}
      </span>
      {count > 0 && (
        <button type="button" className="btn btn-ghost btn-sm" onClick={compared.clear}>Quitar la selección</button>
      )}
    </div>
  )
}
