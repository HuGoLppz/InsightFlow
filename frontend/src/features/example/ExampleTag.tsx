/** La etiqueta que acompaña al nombre de la empresa de ejemplo (D92), donde se enseñe. */

import type { Company } from '../../api/types'
import './Example.css'
import { t } from '../../i18n'

export function ExampleTag({ company }: { company: Company }) {
  return company.is_example ? <span className="badge badge-info example-tag">{t('Ejemplo')}</span> : null
}
