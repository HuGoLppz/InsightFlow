/** Con qué se compara el periodo del panel (D74). Va en la dirección, para poder enlazarlo. */

import { useSearchParams } from 'react-router'
import type { Comparison } from '../../api/types'

export function useComparison(): [Comparison, (comparison: Comparison) => void] {
  const [params, setParams] = useSearchParams()

  function choose(comparison: Comparison) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      if (comparison === 'year') next.set('comparar', 'anual')
      else next.delete('comparar')
      return next
    })
  }
  return [params.get('comparar') === 'anual' ? 'year' : 'previous', choose]
}
