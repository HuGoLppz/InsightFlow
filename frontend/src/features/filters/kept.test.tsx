/** Los filtros que siguen puestos al cambiar de pantalla (D125). */

import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import { company } from '../../test/fixtures'
import { FilterBar } from '../panel/FilterBar'
import { fakeFetch, json } from '../../test/fakeApi'
import { renderWithApi } from '../../test/render'
import { KeptFilters, keep, useScreenLink } from './kept'

const params = (text: string) => new URLSearchParams(text)

describe('lo que se guarda', () => {
  it('lo que la pantalla admite se lee de la dirección; lo demás sigue como estaba', () => {
    const before = { periodo: 'last3m', tienda: 'label:centro' }
    // «Países» no filtra por tienda: la guarda para cuando se vuelva a una que sí.
    expect(keep(before, params('desde=2026-01-01&hasta=2026-01-31&ver=regiones'), '/ventas/paises'))
      .toEqual({ tienda: 'label:centro', desde: '2026-01-01', hasta: '2026-01-31' })
  })

  it('quitar un filtro en la dirección lo quita de verdad', () => {
    expect(keep({ periodo: 'all', tienda: 'label:centro' }, params(''), '/productos')).toEqual({})
  })

  it('una pantalla sin filtros no toca nada', () => {
    expect(keep({ periodo: 'all' }, params('periodo=last30'), '/ajustes')).toEqual({ periodo: 'all' })
  })

  it('el periodo de un producto abierto desde el buscador no pasa a las demás', () => {
    expect(keep({ periodo: 'last3m' }, params('producto=A1&moneda=EUR&periodo=all'), '/productos'))
      .toEqual({ periodo: 'last3m' })
  })
})

function Links() {
  const link = useScreenLink(company)
  return (
    <>
      <p>{link('/productos')}</p>
      <p>{link('/ventas/horarios')}</p>
      <p>{link('/ajustes')}</p>
      <p>{link('/productos', { tienda: 'label:norte' })}</p>
      <p>{link('/ventas/devoluciones', { desde: '2026-02-01', hasta: '2026-02-28' })}</p>
    </>
  )
}

const shown = () => screen.getAllByText(/empresas/).map((p) => decodeURIComponent(p.textContent ?? ''))

describe('los enlaces', () => {
  it('llevan lo guardado que su pantalla admite, y manda lo que dice el propio enlace', () => {
    render(
      <MemoryRouter>
        <KeptFilters.Provider value={{ periodo: 'last3m', comparar: 'anual', tienda: 'label:centro' }}><Links /></KeptFilters.Provider>
      </MemoryRouter>)
    expect(shown()).toEqual([
      '/empresas/c1/productos?periodo=last3m&comparar=anual&tienda=label:centro',
      '/empresas/c1/ventas/horarios?periodo=last3m&tienda=label:centro',
      '/empresas/c1/ajustes',
      '/empresas/c1/productos?periodo=last3m&comparar=anual&tienda=label:norte',
      '/empresas/c1/ventas/devoluciones?tienda=label:centro&desde=2026-02-01&hasta=2026-02-28',
    ])
  })
})

describe('una pantalla que no filtra por lugar', () => {
  const state = {
    coverage: { first: '2025-01-01', last: '2026-12-20' }, period: { from: '2026-12-01', to: '2026-12-20' },
    selection: { preset: 'thisMonth' }, yearStart: 1, choosePreset: () => {}, chooseDates: () => {},
  } as unknown as Parameters<typeof FilterBar>[0]['state']
  const show = (kept: Record<string, string>) => renderWithApi(
    <KeptFilters.Provider value={kept}><FilterBar company={company} state={state} /></KeptFilters.Provider>,
    fakeFetch({ 'GET /companies/c1/origins/values': () => json(200, { dimensions: [
      { dimension: 'store', values: [{ key: 'label:norte', name: 'Lindera Norte' }] }] }) }))

  it('dice que el filtro puesto no cuenta aquí (D135)', async () => {
    show({ tienda: 'label:norte' })
    expect(await screen.findByText(/Aquí no se aplica tu filtro \(Tienda: Lindera Norte\)/)).toBeInTheDocument()
  })

  it('sin filtro no dice nada', () => {
    show({ periodo: 'last3m' })
    expect(screen.queryByText(/no se aplica/)).not.toBeInTheDocument()
  })
})
