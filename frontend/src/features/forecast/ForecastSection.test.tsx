/** Mejora 12 (D112): la estimación de los próximos meses, aparte de lo real. */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { ForecastSection } from './ForecastSection'

const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')

const ready = {
  currency: 'EUR', complete_months: 24, missing_months: 0, last_month: '2025-12-01',
  history: [{ month: '2025-12-01', net_sales: '110.0000' }],
  months: [{ month: '2026-01-01', estimate: '121.00', low: '108.90', high: '133.10' }],
  growth_pct: '10.0', margin_pct: '10.0', typical_error_pct: '4.2', past_estimates: 33,
  notes: ['Aviso del servidor.'],
}

function show(by_currency: unknown[]) {
  const fetch = fakeFetch({
    'GET /companies/c1/indicators/forecast': () => json(200, {
      by_currency, definitions: { estimate: 'Cómo se estima.', interval: 'Cómo es el margen.',
                                  typical_error: 'Cómo es el error.' },
    }),
  })
  renderWithApi(<ForecastSection company={company} place={{}} />, fetch)
}

describe('estimación de los próximos meses', () => {
  it('dice que es una estimación, con su margen y el error medido', async () => {
    show([ready])

    const card = await screen.findByRole('region', { name: /Estimación de los próximos 3 meses/ })
    expect(plain(card.textContent)).toContain('Cómo se estima.')
    expect(plain(card.textContent)).toContain('Error habitual: 4,2 %')
    expect(within(card).getByText('Aviso del servidor.')).toBeInTheDocument()
    await userEvent.click(within(card).getByText('Ver los datos en una tabla'))
    const row = within(card).getByRole('row', { name: /enero de 2026/ })
    expect(plain(row.textContent)).toContain('Estimación')
    expect(plain(row.textContent)).toContain('121,00 EUR')
    expect(plain(row.textContent)).toContain('108,90 EUR – 133,10 EUR')
    expect(plain(within(card).getByRole('row', { name: /diciembre de 2025/ }).textContent)).toContain('Real')
  })

  it('con menos de 24 meses completos dice cuántos faltan', async () => {
    show([{ ...ready, complete_months: 20, missing_months: 4, months: [] }])

    expect(await screen.findByText(
      'Faltan 4 meses completos para poder estimar: hacen falta 24 y hay 20.')).toBeInTheDocument()
    expect(screen.queryByText('Ver los datos en una tabla')).not.toBeInTheDocument()
  })
})
