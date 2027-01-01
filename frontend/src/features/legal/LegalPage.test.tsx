/** Las páginas legales (D147). */

import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { fakeFetch } from '../../test/fakeApi'
import { renderWithApi } from '../../test/render'
import { isComplete, type Owner } from './legal'
import { LegalPage } from './LegalPage'

const OWNER: Owner = { name: 'Comercio Inventado, S. L.', taxId: 'B00000000', address: 'Calle Falsa, 1', hosting: null, email: 'hola@example.com' }

describe('páginas legales', () => {
  it.each(['privacy', 'terms'] as const)('%s dice quién responde', (kind) => {
    const { container } = renderWithApi(<LegalPage kind={kind} owner={OWNER} />, fakeFetch({}))

    expect(container).toHaveTextContent('Comercio Inventado, S. L.')
    expect(container).not.toHaveTextContent('Borrador')
    expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument()
  })

  it('sin los datos de quien la publica, avisa de que es un borrador', () => {
    const empty: Owner = { ...OWNER, taxId: null }
    expect(isComplete(empty)).toBe(false)
    renderWithApi(<LegalPage kind="privacy" owner={empty} />, fakeFetch({}))

    expect(screen.getByRole('note')).toHaveTextContent('Borrador')
  })
})
