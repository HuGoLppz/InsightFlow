/**
 * Tarea 4.2: asistente de importación (InsightFlow.md §6.2, D20).
 *
 * 1. Elegir un perfil de la empresa, o crearlo desde una plantilla incluida.
 * 2. Subir el archivo: la carga queda en cola.
 * 3. La revisión sigue en la página de la carga (T29), a la que lleva al subir.
 *
 * «Importar otro archivo», desde una carga terminada, llega con su perfil ya
 * elegido (`location.state.profileId`).
 *
 * Primer corte: los perfiles salen de las plantillas. Asignar columnas a mano
 * necesitará un endpoint que lea las columnas del archivo, que aún no existe.
 */

import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import type { Company } from '../../api/types'
import { ProfileStep, type ChosenProfile } from './ProfileStep'
import { UploadStep } from './UploadStep'
import './Import.css'

type Step =
  | { kind: 'profile' }
  | { kind: 'upload', profile: ChosenProfile }

export function ImportWizard({ company }: { company: Company }) {
  const navigate = useNavigate()
  const location = useLocation()
  const preselectedId = (location.state as { profileId?: string } | null)?.profileId ?? null
  const [step, setStep] = useState<Step>({ kind: 'profile' })

  return (
    <div className="wizard">
      <Steps current={step.kind === 'profile' ? 0 : 1} />
      {step.kind === 'profile' && (
        <ProfileStep company={company} preselectedId={preselectedId}
                     onChosen={(profile) => setStep({ kind: 'upload', profile })} />
      )}
      {step.kind === 'upload' && (
        <UploadStep
          company={company}
          profile={step.profile}
          onUploaded={(batchId) => navigate(`/empresas/${company.id}/cargas/${batchId}`)}
          onChangeProfile={() => setStep({ kind: 'profile' })}
        />
      )}
    </div>
  )
}

const STEPS = ['Perfil', 'Archivo', 'Revisión']

function Steps({ current }: { current: number }) {
  return (
    <ol className="steps" aria-label="Pasos">
      {STEPS.map((label, index) => (
        <li key={label} aria-current={index === current ? 'step' : undefined}
            className={index < current ? 'step step-done' : 'step'}>
          <span className="step-number" aria-hidden="true">{index + 1}</span>
          {label}
        </li>
      ))}
    </ol>
  )
}
