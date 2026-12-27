/** Borrar la empresa de ejemplo (D92): una confirmación, sin contraseña ni plazo. */

import { useState } from 'react'
import type { Company } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { useDeleteExample } from './useExample'

export function DeleteExample({ company, className }: { company: Company, className: string }) {
  const [asking, setAsking] = useState(false)
  const remove = useDeleteExample(company)
  return (
    <>
      <button type="button" className={className} onClick={() => { remove.reset(); setAsking(true) }}>
        Borrar la de ejemplo
      </button>
      {asking && (
        <ConfirmDialog title="¿Borrar la empresa de ejemplo?" confirmLabel="Borrar" busy={remove.isPending}
                       error={remove.error} onCancel={() => setAsking(false)} onConfirm={() => remove.mutate()}>
          <p>
            Se borra ahora, con sus ventas inventadas. No se pierde nada tuyo y puedes crear otra cuando quieras.
          </p>
        </ConfirmDialog>
      )}
    </>
  )
}
