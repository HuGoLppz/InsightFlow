/**
 * Asistente de importación (InsightFlow.md §6.2, D20; T36).
 *
 * 1. Elegir el archivo: la API lo lee sin guardarlo y comprueba con él cada perfil
 *    de la empresa.
 * 2. Ver qué trae, si se reconoce, e importarlo: la carga queda en cola. Si no, decir
 *    de qué programa viene o qué es cada columna. Un perfil que ya no encaja se puede
 *    corregir (D40).
 * 3. La revisión sigue en la página de la carga (T29), a la que lleva al importar.
 *
 * «Importar otro archivo», desde una carga terminada, llega con su perfil
 * (`location.state.profileId`), que se marca si encaja con el archivo nuevo.
 */

import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import type { Company, Inspection } from '../../api/types'
import { FileStep } from './FileStep'
import { ManyFiles } from './ManyFiles'
import { NewProfileEditor } from './NewProfileEditor'
import { ProfileEditor } from './ProfileEditor'
import { ProfileStep } from './ProfileStep'
import { Steps } from './Steps'
import './Import.css'

type Step =
  | { kind: 'file', file?: File }      // `file`: uno de varios, para leerlo nada más llegar.
  | { kind: 'several', files: File[] }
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
      <Steps current={step.kind === 'file' || step.kind === 'several' ? 0 : 1} />
      {step.kind === 'file' && (
        <FileStep company={company} initial={step.file}
                  onSeveral={(files) => setStep({ kind: 'several', files })}
                  onInspected={(file, inspection) => setStep({ kind: 'profile', file, inspection })} />
      )}
      {step.kind === 'several' && (
        <ManyFiles company={company} files={step.files} onByHand={(file) => setStep({ kind: 'file', file })}
                   onOthers={() => setStep({ kind: 'file' })} />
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
