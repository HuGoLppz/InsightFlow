/**
 * Tarea 4.2: asistente de importación (InsightFlow.md §6.2, D20).
 *
 * 1. Elegir un perfil de la empresa, o crearlo desde una plantilla incluida.
 * 2. Subir el archivo: la carga queda en cola.
 * 3. Seguir su estado mientras el trabajador la procesa.
 * 4. Revisar el resumen y las incidencias, y confirmarla o descartarla.
 *
 * Primer corte: los perfiles salen de las plantillas. Asignar columnas a mano
 * necesitará un endpoint que lea las columnas del archivo, que aún no existe.
 */

import { useState } from 'react'
import type { Company } from '../../api/types'
import { BatchReview } from './BatchReview'
import { ProfileStep, type ChosenProfile } from './ProfileStep'
import { UploadStep } from './UploadStep'

type Step =
  | { kind: 'profile' }
  | { kind: 'upload', profile: ChosenProfile }
  | { kind: 'review', profile: ChosenProfile, batchId: string }

type Props = {
  company: Company
  /** Cada cuánto se consulta el estado de una carga en proceso. */
  pollMs?: number
}

export function ImportWizard({ company, pollMs = 1500 }: Props) {
  const [step, setStep] = useState<Step>({ kind: 'profile' })

  return (
    <section aria-labelledby="import-wizard">
      <h2 id="import-wizard">Importar un archivo de ventas</h2>
      {step.kind === 'profile' && (
        <ProfileStep company={company} onChosen={(profile) => setStep({ kind: 'upload', profile })} />
      )}
      {step.kind === 'upload' && (
        <UploadStep
          company={company}
          profile={step.profile}
          onUploaded={(batchId) => setStep({ kind: 'review', profile: step.profile, batchId })}
          onChangeProfile={() => setStep({ kind: 'profile' })}
        />
      )}
      {step.kind === 'review' && (
        <BatchReview
          company={company}
          batchId={step.batchId}
          pollMs={pollMs}
          onImportAnother={() => setStep({ kind: 'upload', profile: step.profile })}
        />
      )}
    </section>
  )
}
