import type { SortOption } from '../../components/useSort'
import { options } from '../../i18n'

export const MARGIN_SORT: SortOption<'margin'> = options<SortOption<'margin'>, 'label' | 'noun'>(
  [{ id: 'margin', label: 'Margen', noun: 'margen', type: 'number' }], 'label', 'noun')[0]
