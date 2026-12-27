/**
 * Lo que queda de prueba en la empresa abierta y, al acabar, qué se puede hacer y qué no (D94).
 * Los días los cuenta la API, que es quien decide. Sin prueba no aparece.
 */

import type { Company } from '../../api/types'
import { daysLeft, formatDateTime } from '../../format'
import { canExport } from '../../permissions'
import './TrialNotice.css'

export function TrialNotice({ company }: { company: Company }) {
  const { trial } = company
  if (!trial) return null
  const end = formatDateTime(trial.ends_at, company.timezone)
  if (trial.days_left > 0) {
    return <p className="muted small trial-line">Prueba: {daysLeft(trial.days_left)}, hasta el {end}.</p>
  }
  return (
    <p className="notice trial-line">
      La prueba de esta empresa terminó el {end}. Puedes consultar los análisis{canExport(company) && ' y descargarlos'},
      pero no importar, confirmar cargas ni cambiar los ajustes.
    </p>
  )
}
