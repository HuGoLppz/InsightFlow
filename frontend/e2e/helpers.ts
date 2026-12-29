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

/** «Hoy» está abierta: su título dice cómo van las ventas, así que se mira el de la pestaña. */
export async function todayIsOpen(page: Page) {
  await expect(page).toHaveTitle(/^Hoy · /)
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
}

/** Entra y abre su empresa desde la pantalla de elegir empresa. */
export async function logInToCompany(page: Page, user: SeedUser) {
  await logIn(page, user)
  await page.getByRole('link', { name: new RegExp(user.company.name.replace(/[()]/g, '\\$&')) }).click()
  await todayIsOpen(page)
}

/** Abre el menú de la empresa y de quien ha entrado, en la cabecera (T57). */
export async function openAccount(page: Page, company: string) {
  await page.getByRole('banner').getByRole('button', { name: company, exact: true }).click()
  return page.getByRole('dialog', { name: 'Empresa y cuenta' })
}

/** Dónde está cada pantalla: el menú, la sección y, si la sección tiene varias, su nombre en la segunda fila. */
const SCREENS: Record<string, [nav: 'Secciones' | 'Datos y ajustes', section: string, page?: string]> = {
  Hoy: ['Secciones', 'Hoy', 'Resumen'],
  Avisos: ['Secciones', 'Hoy', 'Avisos'],
  'Tiendas, marcas y pagos': ['Secciones', 'Ventas', 'Tiendas, marcas y pagos'],
  Países: ['Secciones', 'Ventas', 'Países'],
  Horarios: ['Secciones', 'Ventas', 'Horarios'],
  Devoluciones: ['Secciones', 'Ventas', 'Devoluciones'],
  Productos: ['Secciones', 'Productos', 'Lo que se vende'],
  Existencias: ['Secciones', 'Productos', 'Existencias'],
  Clientes: ['Secciones', 'Clientes'],
  'Informe del mes': ['Secciones', 'Informes', 'Informe del mes'],
  'Informes a medida': ['Secciones', 'Informes', 'Informes a medida'],
  Impuestos: ['Secciones', 'Informes', 'Impuestos'],
  Importar: ['Datos y ajustes', 'Datos', 'Importar'],
  Cargas: ['Datos y ajustes', 'Datos', 'Cargas'],
  'Cuadrar con tu programa': ['Datos y ajustes', 'Datos', 'Cuadrar con tu programa'],
  Ajustes: ['Datos y ajustes', 'Ajustes', 'Empresa'],
  Objetivos: ['Datos y ajustes', 'Ajustes', 'Objetivos'],
  Archivos: ['Datos y ajustes', 'Ajustes', 'Archivos'],
  Conexiones: ['Datos y ajustes', 'Ajustes', 'Conexiones'],
  Miembros: ['Datos y ajustes', 'Ajustes', 'Miembros'],
  'Copia y borrado': ['Datos y ajustes', 'Ajustes', 'Copia y borrado'],
  Ayuda: ['Datos y ajustes', 'Ayuda'],
}

/** Abre una pantalla desde el menú, y espera a estar en ella. */
export async function openScreen(page: Page, name: string) {
  const [nav, section, screen] = SCREENS[name]
  // «Hoy» lleva detrás sus avisos sin leer.
  const first = page.getByRole('navigation', { name: nav }).getByRole('link', { name: new RegExp(`^${section}( \\d+ sin leer)?$`) })
  await first.click()
  await expect(first).toHaveAttribute('aria-current')
  if (!screen) return
  const second = page.getByRole('navigation', { name: `Pantallas de ${section}` }).getByRole('link', { name: screen, exact: true })
  await second.click()
  await expect(second).toHaveAttribute('aria-current', 'page')
}

const filters = (page: Page) => page.getByRole('region', { name: 'Filtros' })

/** Elige un filtro en «Añadir filtro» y cierra el panel. */
export async function filterBy(page: Page, field: string, option: string) {
  await filters(page).getByRole('button', { name: 'Añadir filtro' }).click()
  await page.getByRole('dialog', { name: 'Filtrar' }).getByLabel(field, { exact: true }).selectOption({ label: option })
  await page.keyboard.press('Escape')
}

export async function choosePeriod(page: Page, name: string) {
  await filters(page).getByRole('button', { name: /^Periodo:/ }).click()
  await page.getByRole('dialog', { name: 'Periodo' }).getByRole('button', { name, exact: true }).click()
}

export async function chooseComparison(page: Page, name: string) {
  await filters(page).getByRole('button', { name: /^(Frente a|Sin comparar)/ }).click()
  await page.getByRole('dialog', { name: 'Comparar con' }).getByRole('button', { name, exact: true }).click()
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
