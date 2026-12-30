import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { MarginFigures } from '../../api/types'
import { MarginCard, MarginCells } from './Margin'

const KNOWN: MarginFigures = {
  available: true, cost: '58.00', margin: '52.00', margin_pct: '47.3', coverage_pct: '68.7', reason: null,
}
const UNKNOWN: MarginFigures = {
  available: false, cost: null, margin: null, margin_pct: null, coverage_pct: '30.0',
  reason: 'solo el 30 % de las ventas tiene coste; hace falta al menos el 50 %',
}

describe('márgenes (D79)', () => {
  it('enseña coste, margen y porcentaje con su cobertura', () => {
    render(<MarginCard currency="EUR" current={KNOWN} previous={null} definition="Cómo." />)

    const card = screen.getByRole('group', { name: 'Margen en EUR' })
    expect(card).toHaveTextContent('58,00 €')
    expect(card).toHaveTextContent('52,00 €')
    expect(card).toHaveTextContent('47,3 %')
    expect(card).toHaveTextContent('El 68,7 % de las ventas tiene coste.')
  })

  it('por debajo de la mitad dice qué falta y cómo añadirlo', () => {
    render(<MarginCard currency="EUR" current={UNKNOWN} previous={null} definition="Cómo." />)

    const card = screen.getByRole('group', { name: 'Margen en EUR' })
    expect(card).toHaveTextContent('Solo el 30 % de las ventas tiene coste')
    expect(card).toHaveTextContent('revierte solo su carga e impórtalo otra vez')
    expect(within(card).queryByText(/con un coste de/)).not.toBeInTheDocument()
  })

  it('en una tabla, sin dato se ve un guion y la cobertura', () => {
    render(<table><tbody><tr><MarginCells margin={UNKNOWN} currency="EUR" /></tr></tbody></table>)

    expect(screen.getAllByRole('cell').map((cell) => cell.textContent?.replace(/\s/g, ' ')))
      .toEqual(['—', '—30,0 % con coste', '—'])
  })
})
