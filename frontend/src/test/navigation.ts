/** Moverse por la cabecera de una empresa, como lo haría quien la usa (T57). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

/** Las cinco secciones. */
export const sections = () => screen.findByRole('navigation', { name: 'Secciones' })

/** «Datos», «Ajustes» y «Ayuda», en un ordenador. */
export const support = () => screen.findByRole('navigation', { name: 'Datos y ajustes' })

/** La segunda fila: las pantallas de la sección abierta. */
export const pagesOf = (section: string) => screen.findByRole('navigation', { name: `Pantallas de ${section}` })

/** Abre el menú de la empresa y la sesión, en un ordenador. */
export async function openAccount(company: string | RegExp = /Empresa de demostración/): Promise<HTMLElement> {
  await userEvent.click(await screen.findByRole('button', { name: company }))
  return screen.getByRole('dialog', { name: 'Empresa y cuenta' })
}

/** Los nombres de los enlaces de un menú, en orden. */
export const linkNames = (nav: HTMLElement) =>
  within(nav).getAllByRole('link').map((link) => link.getAttribute('aria-label') ?? link.textContent)
