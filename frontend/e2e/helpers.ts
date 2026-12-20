/** Datos y pasos comunes de las pruebas de punta a punta (T34). */

import { expect, type Browser, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import path from 'node:path'

type SeedUser = {
  email: string
  display_name: string
  company: { id: string, name: string, timezone: string }
}

/** Los mismos datos que crea backend/scripts/e2e_backend.py. */
export const seed: { password: string, users: [SeedUser, SeedUser] } =
  JSON.parse(readFileSync(path.join(import.meta.dirname, 'seed.json'), 'utf-8'))

export const [ana, bruno] = seed.users

/** El archivo ficticio del TPV, el de los tests del backend (IMPORT_FORMAT.md §4). */
export const TPV_FILE = path.resolve(
  import.meta.dirname, '..', '..', 'backend', 'sample-data', 'examples', 'tpv_tienda_cases.csv')

/** Una tienda online ficticia con otra estructura: su perfil se crea con el asistente. */
export const SHOP_FILE = path.resolve(
  import.meta.dirname, '..', '..', 'backend', 'sample-data', 'examples', 'tienda_online_cases.csv')

export async function logIn(page: Page, user: SeedUser, password = seed.password) {
  await page.goto('/')
  await page.getByLabel('Email').fill(user.email)
  await page.getByLabel('Contraseña').fill(password)
  await page.getByRole('button', { name: 'Entrar' }).click()
}

/** Entra y abre su empresa desde la pantalla de elegir empresa. */
export async function logInToCompany(page: Page, user: SeedUser) {
  await logIn(page, user)
  await page.getByRole('link', { name: new RegExp(user.company.name.replace(/[()]/g, '\\$&')) }).click()
  await expect(page.getByRole('heading', { name: 'Panel general' })).toBeVisible()
}

/** Otro navegador, sin la sesión de nadie: como el de una persona invitada. */
export async function freshPage(browser: Browser): Promise<Page> {
  return (await browser.newContext()).newPage()
}

/** Desde «Miembros», invita a alguien con un rol y devuelve el enlace (D44). */
export async function invite(page: Page, email: string, role: string): Promise<string> {
  const form = page.getByRole('form', { name: 'Invitar a una persona' })
  await form.getByLabel('Email').fill(email)
  await form.getByLabel('Rol').selectOption({ label: role })
  await form.getByRole('button', { name: 'Invitar' }).click()
  const link = page.getByRole('textbox', { name: 'Enlace de la invitación' })
  await expect(page.getByText(`Envía este enlace a ${email}`)).toBeVisible()
  return link.inputValue()
}
