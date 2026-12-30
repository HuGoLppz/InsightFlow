/** Manejar la barra de filtros en las pruebas: abre cada menú y elige. */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

const bar = async () => within(await screen.findByRole('region', { name: 'Filtros' }))

export async function openPeriod(): Promise<HTMLElement> {
  await userEvent.click((await bar()).getByRole('button', { name: /^Periodo:/ }))
  return screen.getByRole('dialog', { name: 'Periodo' })
}

export async function choosePeriod(name: string) {
  await userEvent.click(within(await openPeriod()).getByRole('button', { name }))
}

export async function openComparison(): Promise<HTMLElement> {
  await userEvent.click((await bar()).getByRole('button', { name: /^(Frente a|Sin comparar)/ }))
  return screen.getByRole('dialog', { name: 'Comparar con' })
}

export async function chooseComparison(name: string) {
  await userEvent.click(within(await openComparison()).getByRole('button', { name }))
}

export async function openFilters(): Promise<HTMLElement> {
  await userEvent.click((await bar()).getByRole('button', { name: 'Añadir filtro' }))
  return screen.getByRole('dialog', { name: 'Filtrar' })
}
