/** Por qué una carga no se ha confirmado sola, aunque su perfil lo pida (D138). */

import type { Batch } from '../../api/types'
import { labels } from '../../i18n'

export const REVIEW_REASONS: Record<NonNullable<Batch['review_reason']>, string> = labels({
  errors: 'hay filas con errores.',
  first_load: 'es la primera con este perfil tal como está ahora.',
  new_currency: 'trae una moneda que no había en las anteriores.',
  future_dates: 'hay ventas con una fecha futura.',
  unusual_amount: 'las ventas por día son muy distintas de las de las cargas anteriores.',
  unclear_repeats: 'hay líneas que parecen repetidas y no llevan número de pedido.',
  nothing_new: 'todas sus líneas ya están en otra carga.',
  no_permission: 'quien la subió ya no puede importar en esta empresa.',
})
