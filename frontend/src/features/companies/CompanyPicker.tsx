/** Elegir una de las empresas del usuario o crear una nueva (D22). */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ROLE_LABELS } from '../../labels'

// La misma zona por defecto que la API (D24).
const DEFAULT_TIMEZONE = 'Europe/Madrid'

type Props = {
  companies: Company[]
  onSelect: (company: Company) => void
}

export function CompanyPicker({ companies, onSelect }: Props) {
  return (
    <main>
      <h1>Elige una empresa</h1>
      {companies.length === 0
        ? <p>Todavía no tienes ninguna empresa. Crea la primera.</p>
        : (
          <ul>
            {companies.map((company) => (
              <li key={company.id}>
                <button type="button" onClick={() => onSelect(company)}>{company.name}</button>
                {' '}({ROLE_LABELS[company.role]})
              </li>
            ))}
          </ul>
        )}
      <CreateCompanyForm onCreated={onSelect} />
    </main>
  )
}

function CreateCompanyForm({ onCreated }: { onCreated: (company: Company) => void }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [timezone, setTimezone] = useState(DEFAULT_TIMEZONE)

  const create = useMutation({
    mutationFn: api.createCompany,
    onSuccess: (company) => {
      // Se añade a la lista al momento, para poder entrar sin esperar a recargarla.
      queryClient.setQueryData<Company[]>(['companies'], (old = []) => [...old, company])
      void queryClient.invalidateQueries({ queryKey: ['companies'] })
      onCreated(company)
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    create.mutate({ name, timezone })
  }

  return (
    <section aria-labelledby="create-company">
      <h2 id="create-company">Crear una empresa</h2>
      <form onSubmit={submit}>
        <p>
          <label htmlFor="company-name">Nombre</label>{' '}
          <input id="company-name" value={name} onChange={(e) => setName(e.target.value)}
                 required maxLength={200} />
        </p>
        <p>
          <label htmlFor="company-timezone">Zona horaria (nombre IANA)</label>{' '}
          <input id="company-timezone" value={timezone} onChange={(e) => setTimezone(e.target.value)}
                 required />
          {' '}Los indicadores agrupan las ventas por día, semana y mes en esta zona.
        </p>
        <ErrorMessage error={create.error} />
        <button type="submit" disabled={create.isPending}>Crear empresa</button>
      </form>
    </section>
  )
}
