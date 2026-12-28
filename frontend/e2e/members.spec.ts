/**
 * Gestión de miembros (D44 a D46) de punta a punta: la propietaria invita, cada
 * persona acepta en su propio navegador, ve solo lo que su rol permite y, al
 * quitarla, pierde el acceso.
 *
 * Las pruebas van en orden y comparten estado. Al terminar, la empresa de Ana
 * vuelve a tener solo a Ana: las pruebas de aislamiento cuentan con eso.
 */

import { expect, test, type Page } from '@playwright/test'
import { ana, bruno, freshPage, invite, logInToCompany, openAccount, openScreen, seed } from './helpers.ts'

test.describe.configure({ mode: 'serial' })

const carla = { email: 'carla@tienda-centro.example', name: 'Carla (pruebas)' }
const members = `/empresas/${ana.company.id}/ajustes/miembros`

let owner: Page
let carlaLink: string

test.beforeAll(async ({ browser }) => {
  owner = await freshPage(browser)
  await logInToCompany(owner, ana)
  await owner.goto(members)
})

test.afterAll(async () => {
  await owner.context().close()
})

test('la propietaria invita a una persona nueva y ve el enlace', async () => {
  carlaLink = await invite(owner, carla.email, 'Analista')

  // El token va tras «#»: esa parte de la dirección no sale del navegador.
  expect(carlaLink).toMatch(/\/invitacion#[\w-]{20,}$/)
  await expect(owner.getByRole('table', { name: 'Invitaciones pendientes' })
    .getByRole('row', { name: new RegExp(carla.email) })).toContainText('Analista')
})

test('la persona nueva crea su cuenta con el enlace y solo ve lo de su rol', async ({ browser }) => {
  const page = await freshPage(browser)
  await page.goto(carlaLink)
  await expect(page.getByRole('heading', { name: `Invitación a ${ana.company.name}` })).toBeVisible()

  const form = page.getByRole('form', { name: 'Crear mi cuenta' })
  await form.getByLabel('Tu nombre').fill(carla.name)
  await form.getByLabel('Elige una contraseña').fill(seed.password)
  await form.getByRole('button', { name: 'Crear mi cuenta y entrar' }).click()

  await expect(page.getByRole('heading', { level: 1, name: 'Hoy' })).toBeVisible()
  await openScreen(page, 'Cargas')
  await expect(page.getByRole('navigation', { name: 'Pantallas de Datos' }).getByRole('link', { name: 'Importar' })).toHaveCount(0)

  // Sin permiso para cambiar la empresa, «Ajustes» solo tiene los miembros.
  await page.getByRole('navigation', { name: 'Datos y ajustes' }).getByRole('link', { name: 'Ajustes' }).click()
  await expect(page.getByText('Solo el propietario de la empresa ve y gestiona sus miembros. Tu rol es Analista.'))
    .toBeVisible()
  await expect(page.getByRole('table', { name: 'Miembros' })).toHaveCount(0)
  await page.context().close()
})

test('el enlace ya usado no sirve otra vez', async ({ browser }) => {
  const page = await freshPage(browser)
  await page.goto(carlaLink)

  await expect(page.getByText('Esta invitación no existe, ya se ha usado o ha caducado')).toBeVisible()
  await expect(page.getByRole('form')).toHaveCount(0)
  await page.context().close()
})

test('quien ya tiene cuenta entra con su contraseña y acepta', async ({ browser }) => {
  await owner.reload()
  const link = await invite(owner, bruno.email, 'Lector')

  const page = await freshPage(browser)
  await page.goto(link)
  await page.getByRole('button', { name: 'Ya tengo cuenta' }).click()
  const form = page.getByRole('form', { name: 'Entrar con mi cuenta' })
  await form.getByLabel('Contraseña').fill(seed.password)
  await form.getByRole('button', { name: 'Entrar y aceptar' }).click()

  await expect(page.getByRole('heading', { level: 1, name: 'Hoy' })).toBeVisible()
  const account = await openAccount(page, ana.company.name)
  await expect(account.getByText(`Lector · ${ana.company.timezone}`, { exact: true })).toBeVisible()
  await page.keyboard.press('Escape')

  // Un lector consulta, pero no importa: ni desde el menú, ni por la dirección, ni con la API.
  await openScreen(page, 'Cargas')
  await expect(page.getByRole('navigation', { name: 'Pantallas de Datos' }).getByRole('link', { name: 'Importar' })).toHaveCount(0)
  await page.goto(`/empresas/${ana.company.id}/datos/importar`)
  await expect(page.getByLabel('Archivo CSV o Excel')).toHaveCount(0)
  const upload = await page.request.post(`/api/companies/${ana.company.id}/imports/inspect`, {
    headers: { Origin: new URL(page.url()).origin },
    multipart: { file: { name: 'ventas.csv', mimeType: 'text/csv', buffer: Buffer.from('Fecha,Importe\n') } },
  })
  expect(upload.status()).toBe(403)
  expect((await upload.json()).detail).toContain('no permite importar')
  const exported = await page.request.get(`/api/companies/${ana.company.id}/products/export`, {
    params: { currency: 'EUR', date_from: '2025-01-01', date_to: '2025-12-31' } })
  expect(exported.status()).toBe(403)     // Ni exporta (D72).
  await page.context().close()

  // Para la propietaria, ya no está pendiente: es miembro.
  await owner.reload()
  await expect(owner.getByRole('table', { name: 'Miembros' }).getByRole('row', { name: /Bruno/ })).toBeVisible()
  await expect(owner.getByText('No hay invitaciones pendientes.')).toBeVisible()
})

test('al quitarla, la persona pierde el acceso en su siguiente paso', async ({ browser }) => {
  const page = await freshPage(browser)
  await logInToCompany(page, { ...ana, email: carla.email })

  for (const name of [carla.name, bruno.display_name]) {
    await owner.getByRole('button', { name: `Quitar a ${name}` }).click()
    await owner.getByRole('dialog').getByRole('button', { name: 'Quitar de la empresa' }).click()
    await expect(owner.getByText(`${name} ya no es miembro de la empresa.`)).toBeVisible()
  }
  await expect(owner.getByRole('table', { name: 'Miembros' }).getByRole('row')).toHaveCount(2) // cabecera y Ana

  // Su sesión sigue abierta, pero la API ya no le da nada de la empresa.
  expect((await page.request.get(`/api/companies/${ana.company.id}/imports`)).status()).toBe(404)
  await page.reload()
  await expect(page.getByText('Esta empresa no existe o no tienes acceso a ella.')).toBeVisible()
  await page.context().close()
})
