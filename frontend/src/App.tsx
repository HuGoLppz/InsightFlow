/**
 * Tarea 4.1: carga las empresas del usuario y abre la elegida.
 *
 * La empresa elegida se recuerda en el navegador (localStorage). Solo es una
 * comodidad: la API comprueba en cada petición que el usuario tiene acceso.
 */

import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useApi } from './api/context'
import type { Company } from './api/types'
import { ErrorMessage } from './components/ErrorMessage'
import { CompanyPicker } from './features/companies/CompanyPicker'
import { ImportWizard } from './features/imports/ImportWizard'
import { ROLE_LABELS } from './labels'

export const SELECTED_COMPANY_KEY = 'insightflow.companyId'

export default function App() {
  const api = useApi()
  const companies = useQuery({ queryKey: ['companies'], queryFn: api.listCompanies })
  const [selectedId, setSelectedId] = useState(() => localStorage.getItem(SELECTED_COMPANY_KEY))

  function select(companyId: string | null) {
    if (companyId) localStorage.setItem(SELECTED_COMPANY_KEY, companyId)
    else localStorage.removeItem(SELECTED_COMPANY_KEY)
    setSelectedId(companyId)
  }

  const selected = companies.data?.find((c) => c.id === selectedId)
  const forgotten = companies.isSuccess && selectedId !== null && !selected

  // La empresa recordada ya no está entre las suyas (borrada, o sin acceso): se
  // olvida en el navegador. En pantalla basta con no encontrarla, que muestra la lista.
  useEffect(() => {
    if (forgotten) localStorage.removeItem(SELECTED_COMPANY_KEY)
  }, [forgotten])

  if (companies.isPending) return <p>Cargando empresas…</p>
  if (companies.isError) return <ErrorMessage error={companies.error} />
  if (!selected) {
    return <CompanyPicker companies={companies.data} onSelect={(company) => select(company.id)} />
  }
  return <CompanyWorkspace company={selected} onLeave={() => select(null)} />
}

function CompanyWorkspace({ company, onLeave }: { company: Company, onLeave: () => void }) {
  return (
    <>
      <header>
        <h1>{company.name}</h1>
        <p>
          Tu rol: {ROLE_LABELS[company.role]}. Zona horaria: {company.timezone}.
        </p>
        <button type="button" onClick={onLeave}>Cambiar de empresa</button>
      </header>
      <main>
        <ImportWizard company={company} />
      </main>
    </>
  )
}
