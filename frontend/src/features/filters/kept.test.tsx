/** Los filtros que siguen puestos al cambiar de pantalla (D125). */

import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import { company } from '../../test/fixtures'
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
