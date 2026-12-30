/** Los formatos de fecha del importador, escritos para quien los elige. */

import { t } from '../../i18n'

/** Los más habituales, para cuando los valores no dicen cuál es. Vacío es ISO 8601 o fecha de Excel. */
export const COMMON_DATE_FORMATS = [
  '', '%d/%m/%Y', '%d/%m/%Y %H:%M', '%m/%d/%Y', '%m/%d/%Y %H:%M', '%d-%m-%Y', '%d.%m.%Y',
]

/** «%d/%m/%Y %H:%M» → «día/mes/año hora». */
export function dateFormatName(format: string): string {
  if (!format) return t('año-mes-día')
  return format.replace(/%H:%M(:%S)?/, t('hora')).replace(' %z', ` ${t('y zona')}`)
    .replace('%d', t('día')).replace('%m', t('mes')).replace('%Y', t('año'))
}
