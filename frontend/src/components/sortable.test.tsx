/** Ordenar una tabla por cualquier columna (mejora 35, T55). */

import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router'
import { describe, expect, it } from 'vitest'
import { SortHeader, SortSelect } from './sortable'
import { sortRows, useSort, type SortOption } from './useSort'

type Id = 'name' | 'amount'
const OPTIONS: SortOption<Id>[] = [
  { id: 'amount', label: 'Importe', noun: 'importe', type: 'number' },
  { id: 'name', label: 'Nombre', noun: 'nombre', type: 'text' },
]
const ROWS = [
  { name: 'beta', amount: '5' }, { name: 'Árbol', amount: null }, { name: 'alfa', amount: '40' },
  { name: null, amount: '5' },
]

function Table() {
  const sort = useSort('orden', OPTIONS, 'amount')
  const rows = sortRows(ROWS, sort, { name: (r) => r.name, amount: (r) => r.amount })
  return (
    <>
      <SortSelect sort={sort} what="filas" />
      <table>
        <caption>Filas, {sort.caption}</caption>
        <thead><tr>
          <SortHeader sort={sort} id="name">Nombre</SortHeader>
          <SortHeader sort={sort} id="amount" className="num">Importe</SortHeader>
        </tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}><td>{r.name ?? '—'}</td><td>{r.amount ?? '—'}</td></tr>)}</tbody>
      </table>
      <output aria-label="dirección">{useLocation().search}</output>
    </>
  )
}

const show = (route = '/') => render(<MemoryRouter initialEntries={[route]}><Table /></MemoryRouter>)
const names = () => screen.getAllByRole('row').slice(1).map((row) => within(row).getAllByRole('cell')[0].textContent)
const address = () => screen.getByRole('status', { name: 'dirección' })
const header = (name: string) => screen.getByRole('columnheader', { name })

describe('ordenar una tabla', () => {
  it('abre con su orden, sin tocar la dirección, y dice cuál es la columna', () => {
    show()
    expect(names()).toEqual(['alfa', 'beta', '—', 'Árbol'])       // Los empates, como llegaron.
    expect(header('Importe')).toHaveAttribute('aria-sort', 'descending')
    expect(header('Nombre')).not.toHaveAttribute('aria-sort')
    expect(screen.getByRole('table')).toHaveAccessibleName('Filas, de más a menos importe')
    expect(address()).toBeEmptyDOMElement()
  })

  it('pulsar una cabecera ordena por ella y volver a pulsarla le da la vuelta; sin dato, al final', async () => {
    show('/?pais=ES')
    await userEvent.click(screen.getByRole('button', { name: 'Nombre' }))
    expect(names()).toEqual(['alfa', 'Árbol', 'beta', '—'])
    expect(header('Nombre')).toHaveAttribute('aria-sort', 'ascending')
    expect(address()).toHaveTextContent('?pais=ES&orden=name')

    await userEvent.click(screen.getByRole('button', { name: 'Nombre' }))
    expect(names()).toEqual(['beta', 'Árbol', 'alfa', '—'])
    expect(address()).toHaveTextContent('orden=name.desc')

    await userEvent.click(screen.getByRole('button', { name: 'Importe' }))
    expect(address()).toHaveTextContent(/^\?pais=ES$/)
  })

  it('sin cabecera a la vista se ordena con «Ordenar por» y el botón del sentido', async () => {
    show('/?orden=name.desc')
    const select = screen.getByRole('combobox', { name: 'Ordenar por: filas' })
    expect(select).toHaveValue('name')
    await userEvent.click(screen.getByRole('button', { name: 'De la Z a la A' }))
    expect(address()).toHaveTextContent(/orden=name$/)
    await userEvent.selectOptions(select, 'Importe')
    expect(screen.getByRole('button', { name: 'De mayor a menor' })).toBeInTheDocument()
  })

  it('una dirección que no vale abre con el orden de siempre', () => {
    show('/?orden=precio.arriba')
    expect(header('Importe')).toHaveAttribute('aria-sort', 'descending')
  })
})
