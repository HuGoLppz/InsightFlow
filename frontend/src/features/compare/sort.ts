import type { SortOption } from '../../components/useSort'
import { options } from '../../i18n'

/** El orden por diferencia (D120): solo se ofrece si se compara. Empieza por las mayores caídas. */
export const CHANGE_SORT: SortOption<'change'> = options<SortOption<'change'>, 'label' | 'noun'>(
  [{ id: 'change', label: 'Diferencia', noun: 'diferencia', type: 'number', first: 'asc' }], 'label', 'noun')[0]
