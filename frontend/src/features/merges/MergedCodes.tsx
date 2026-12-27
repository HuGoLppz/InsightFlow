/** Qué códigos reúne el cliente o el producto de una ficha (D118). Si no reúne ninguno, nada. */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { CodeKind, Company } from '../../api/types'
import { codeLabel } from './texts'
import { t } from '../../i18n'

export function MergedCodes({ company, kind, code }: { company: Company, kind: CodeKind, code: string }) {
  const api = useApi()
  const group = useQuery({
    queryKey: ['merge-group', company.id, kind, code],
    queryFn: () => api.getMergeGroup(company.id, kind, code),
  })
  const data = group.data
  if (!data || data.codes.length === 0) return null
  return (
    <p className="muted small merged-codes">
      {t('Reúne las ventas de varios códigos: {main} (el principal), {codes}.', {
        main: data.main_code, codes: data.codes.map((c) => codeLabel(c.code, c.name)).join(', '),
      })}
    </p>
  )
}
