/** Por qué un archivo no se va a poder importar, con lo que se ve sin leerlo; null si puede que sí. */

import { formatBytes } from '../../format'
import { t } from '../../i18n'

const MAX_BYTES = 50 * 1024 * 1024

export function refusal(file: File): string | null {
  if (!/\.(csv|xlsx)$/i.test(file.name)) {
    return t('«{file}» no es un CSV ni un Excel (.xlsx). Guárdalo o expórtalo en uno de esos formatos y vuelve a elegirlo.', { file: file.name })
  }
  if (file.size > MAX_BYTES) {
    return t('«{file}» ocupa {size} y el máximo son 50 MB. Expórtalo por partes, por ejemplo por meses.', { file: file.name, size: formatBytes(file.size) })
  }
  return null
}
