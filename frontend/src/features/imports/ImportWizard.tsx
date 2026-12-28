/**
 * Asistente de importación (InsightFlow.md §6.2, D20; T36).
 *
 * 1. Elegir el archivo: la API lo lee sin guardarlo y comprueba con él cada perfil
 *    de la empresa.
 * 2. Elegir un perfil que encaje, o crearlo desde una plantilla, e importar: la
 *    carga queda en cola. Un perfil que no encaja se puede corregir (D40), y se
 *    puede crear uno nuevo asignando las columnas a mano.
 * 3. La revisión sigue en la página de la carga (T29), a la que lleva al importar.
 *
 * «Importar otro archivo», desde una carga terminada, llega con su perfil
 * (`location.state.profileId`), que se marca si encaja con el archivo nuevo.
 */

import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import type { Company, Inspection } from '../../api/types'
import { FileStep } from './FileStep'
import { NewProfileEditor } from './NewProfileEditor'
import { ProfileEditor } from './ProfileEditor'
import { ProfileStep } from './ProfileStep'
import './Import.css'
import { labels, t } from '../../i18n'

type Step =
  | { kind: 'file' }
  // `wantedId`: el perfil que se marca si encaja (el recién corregido).
  | { kind: 'profile', file: File, inspection: Inspection, wantedId?: string }
  | { kind: 'edit', file: File, inspection: Inspection, profileId: string }
  | { kind: 'new', file: File, inspection: Inspection }

export function ImportWizard({ company }: { company: Company }) {
  const navigate = useNavigate()
  const location = useLocation()
  const preselectedId = (location.state as { profileId?: string } | null)?.profileId ?? null
  const [step, setStep] = useState<Step>({ kind: 'file' })

  return (
    <div className="wizard">
      <Steps current={step.kind === 'file' ? 0 : 1} />
      {step.kind === 'file' && (
        <FileStep company={company}
                  onInspected={(file, inspection) => setStep({ kind: 'profile', file, inspection })} />
      )}
      {step.kind === 'profile' && (
        <ProfileStep
          company={company}
          file={step.file}
          inspection={step.inspection}
          preselectedId={step.wantedId ?? preselectedId}
          onUploaded={(batchId) => navigate(`/empresas/${company.id}/datos/cargas/${batchId}`)}
          onChangeFile={() => setStep({ kind: 'file' })}
          onCorrect={(profileId, inspection) =>
            setStep({ kind: 'edit', file: step.file, inspection, profileId })}
          onCreateNew={(inspection) => setStep({ kind: 'new', file: step.file, inspection })}
        />
      )}
      {step.kind === 'edit' && (
        <ProfileEditor
          company={company}
          file={step.file}
          inspection={step.inspection}
          profileId={step.profileId}
          onSaved={(profileId, inspection) =>
            setStep({ kind: 'profile', file: step.file, inspection, wantedId: profileId })}
          onCancel={() => setStep({ kind: 'profile', file: step.file, inspection: step.inspection })}
        />
      )}
      {step.kind === 'new' && (
        <NewProfileEditor
          company={company}
          file={step.file}
          inspection={step.inspection}
          onSaved={(profileId, inspection) =>
            setStep({ kind: 'profile', file: step.file, inspection, wantedId: profileId })}
          onCancel={() => setStep({ kind: 'profile', file: step.file, inspection: step.inspection })}
        />
      )}
    </div>
  )
}

const STEPS = labels({ file: 'Archivo', profile: 'Perfil', review: 'Revisión' })

function Steps({ current }: { current: number }) {
  return (
    <ol className="steps" aria-label={t('Pasos')}>
      {Object.values(STEPS).map((label, index) => (
        <li key={label} aria-current={index === current ? 'step' : undefined}
            className={index < current ? 'step step-done' : 'step'}>
          <span className="step-number" aria-hidden="true">{index + 1}</span>
          {label}
        </li>
      ))}
    </ol>
  )
}
