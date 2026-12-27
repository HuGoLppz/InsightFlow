/** Datos y pasos comunes de las pruebas de punta a punta (T34). */

import { expect, type Browser, type Page } from '@playwright/test'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'

type SeedUser = {
  email: string
  display_name: string
  company: { id: string, name: string, timezone: string }
}

/** Los mismos datos que crea backend/scripts/e2e_backend.py. */
export const seed: { password: string, users: [SeedUser, SeedUser, SeedUser, SeedUser] } =
  JSON.parse(readFileSync(path.join(import.meta.dirname, 'seed.json'), 'utf-8'))

/** Ana y Bruno son de casi todas las pruebas; Carla y Darío, de una cada uno (con empresa propia). */
export const [ana, bruno, carla, dario] = seed.users

/** El archivo ficticio del TPV, el de los tests del backend (IMPORT_FORMAT.md §4). */
export const TPV_FILE = path.resolve(
  import.meta.dirname, '..', '..', 'backend', 'sample-data', 'examples', 'tpv_tienda_cases.csv')

/** Una tienda online ficticia con otra estructura: su perfil se crea con el asistente. */
export const SHOP_FILE = path.resolve(
  import.meta.dirname, '..', '..', 'backend', 'sample-data', 'examples', 'tienda_online_cases.csv')

export async function logIn(page: Page, user: SeedUser, password = seed.password) {
  await page.goto('/entrar')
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

/** Abre el menú de quien ha entrado, al pie de la barra lateral (T51). */
export function openSessionMenu(page: Page, user: SeedUser) {
  return page.getByRole('complementary').getByText(user.email).click()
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
  // El correo también sale, pero aquí se usa el enlace de la pantalla (D59).
  await expect(page.getByText(`Correo enviado a ${email}`)).toBeVisible()
  return link.inputValue()
}

/** Donde escribe los correos el backend de pruebas (MAIL_DIR en scripts/e2e_backend.py). */
const MAIL_FOLDER = path.resolve(import.meta.dirname, '..', '..', 'storage', 'e2e', 'correo')

/** El texto del último correo enviado a esa dirección; vacío si no hay ninguno. */
export function lastMailTo(email: string): string {
  if (!existsSync(MAIL_FOLDER)) return ''
  // Los nombres empiezan por la hora: el último es el más reciente.
  for (const name of readdirSync(MAIL_FOLDER).sort().reverse()) {
    const [head, ...rest] = readFileSync(path.join(MAIL_FOLDER, name), 'utf-8').split(/\r?\n\r?\n/)
    if (!head.includes(`To: ${email}`)) continue
    const body = rest.join('\n\n')
    if (/Transfer-Encoding: base64/i.test(head)) return Buffer.from(body, 'base64').toString('utf-8')
    if (!/Transfer-Encoding: quoted-printable/i.test(head)) return body
    return body.replace(/=\r?\n/g, '').replace(/(?:=[0-9A-F]{2})+/g,
      (bytes) => Buffer.from(bytes.replaceAll('=', ''), 'hex').toString('utf-8'))
  }
  return ''
}
