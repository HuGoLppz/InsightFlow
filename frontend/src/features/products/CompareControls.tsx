/** Elegir filas de una tabla para compararlas (D54). */

import { MAX_COMPARED, type Compared } from './useCompared'
import { t } from '../../i18n'

const TEXTS = {
  product: {
    none: () => t('Marca de 2 a {max} productos en «Comparar» para verlos juntos.', { max: MAX_COMPARED }),
    one: () => t('Marca otro producto para comparar.'),
  },
  category: {
    none: () => t('Marca de 2 a {max} categorías en «Comparar» para verlas juntas.', { max: MAX_COMPARED }),
    one: () => t('Marca otra categoría para comparar.'),
  },
}

export function CompareCell({ compared, id, label }: { compared: Compared, id: string, label: string }) {
  const checked = compared.has(id)
  return (
    <td className="compare-cell cell-lead">
      {/* El `label` agranda lo que responde al dedo; el nombre lo da `aria-label`. */}
      <label className="compare-box">
        <input type="checkbox" aria-label={t('Comparar {name}', { name: label })} checked={checked}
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
        {count === 0 && TEXTS[one].none()}
        {count === 1 && TEXTS[one].one()}
        {count > 1 && t('Comparando {count} de un máximo de {max}.', { count, max: MAX_COMPARED })}
      </span>
      {count > 0 && (
        <button type="button" className="btn btn-ghost btn-sm" onClick={compared.clear}>{t('Quitar la selección')}</button>
      )}
    </div>
  )
}
