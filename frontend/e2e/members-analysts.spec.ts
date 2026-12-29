/**
 * Los analistas que importan (D47 a D49) de punta a punta: la propietaria decide
 * si los analistas de su empresa importan; un analista importa entonces con el
 * perfil que ya hay, confirma la carga y no puede revertirla.
 *
 * Va después de import.spec.ts, que crea el perfil del TPV en la empresa de Ana
 * (Playwright ejecuta los archivos por orden alfabético, de uno en uno). Al
 * terminar, la empresa queda como estaba: la carga revertida, el ajuste
 * desactivado y Bruno fuera, porque members.spec.ts y wizard.spec.ts cuentan con eso.
 */

import { expect, test, type Page } from '@playwright/test'
import { ana, bruno, freshPage, invite, logInToCompany, openAccount, openScreen, seed, TPV_FILE } from './helpers.ts'

test.describe.configure({ mode: 'serial' })

const company = `/empresas/${ana.company.id}`
const SETTING = 'Los analistas pueden importar'

let owner: Page
let analyst: Page
let batchUrl: string

const importLink = (page: Page) =>
  page.getByRole('navigation', { name: 'Pantallas de Datos' }).getByRole('link', { name: 'Importar' })

test.beforeAll(async ({ browser }) => {
  owner = await freshPage(browser)
  await logInToCompany(owner, ana)
  await owner.goto(`${company}/miembros`)

  // Bruno entra en la empresa de Ana como analista, con la cuenta que ya tiene.
  const link = await invite(owner, bruno.email, 'Analista')
  analyst = await freshPage(browser)
  await analyst.goto(link)
  await analyst.getByRole('button', { name: 'Ya tengo cuenta' }).click()
  const form = analyst.getByRole('form', { name: 'Entrar con mi cuenta' })
  await form.getByLabel('Contraseña').fill(seed.password)
  await form.getByRole('button', { name: 'Entrar y aceptar' }).click()
  const account = await openAccount(analyst, ana.company.name)
  await expect(account.getByText(`Analista · ${ana.company.timezone}`, { exact: true })).toBeVisible()
  await analyst.keyboard.press('Escape')
})

test.afterAll(async () => {
  await analyst.context().close()
  await owner.context().close()
})

test('de entrada, un analista no importa y se le dice quién puede permitirlo', async () => {
  await openScreen(analyst, 'Cargas')
  await expect(importLink(analyst)).toHaveCount(0)
  await analyst.goto(`${company}/importar`)
  await expect(analyst.getByText('El propietario puede permitir que los analistas importen, en «Miembros».'))
    .toBeVisible()
  await expect(analyst.getByLabel('Archivo CSV o Excel')).toHaveCount(0)
})

test('la propietaria lo permite en «Miembros»', async () => {
  await owner.reload()
  const setting = owner.getByRole('checkbox', { name: SETTING })
  await expect(setting).not.toBeChecked()
  await setting.check()
  await expect(owner.getByText('Los analistas ya pueden importar.')).toBeVisible()
})

test('el analista importa con el perfil que ya hay, sin crear ni corregir perfiles', async () => {
  await analyst.goto(company)
  await openScreen(analyst, 'Importar')
  await analyst.getByLabel('Archivo CSV o Excel').setInputFiles(TPV_FILE)

  await expect(analyst.getByRole('heading', { name: 'Lo reconocemos: «Ejemplo ficticio: TPV de tienda»' })).toBeVisible()
  await expect(analyst.getByRole('button', { name: 'Cambiar sus columnas' })).toHaveCount(0)
  await expect(analyst.getByRole('heading', { name: '¿De qué programa viene?' })).toHaveCount(0)
  await analyst.getByRole('button', { name: 'Importar estas ventas' }).click()

  await expect(analyst.getByText('Pendiente de revisar', { exact: true })).toBeVisible()
  batchUrl = analyst.url()
})

test('confirma la carga, pero no puede revertirla', async () => {
  await analyst.getByRole('button', { name: 'Confirmar la carga' }).click()
  await expect(analyst.getByText('Carga confirmada: sus líneas ya cuentan en los análisis.')).toBeVisible()
  await expect(analyst.getByRole('link', { name: 'Importar otro archivo' })).toBeVisible()
  await expect(analyst.getByRole('button', { name: 'Revertir la carga' })).toHaveCount(0)

  // Tampoco por la API (D48).
  const batchId = batchUrl.split('/').pop()
  const reverted = await analyst.request.post(`/api/companies/${ana.company.id}/imports/${batchId}/revert`)
  expect(reverted.status()).toBe(403)
})

test('la propietaria sí la revierte, y al quitar el ajuste el analista deja de importar', async () => {
  await owner.goto(batchUrl)
  await owner.getByRole('button', { name: 'Revertir la carga' }).click()
  await owner.getByRole('dialog').getByRole('button', { name: 'Revertir la carga' }).click()
  await expect(owner.getByText('Carga revertida: sus líneas ya no cuentan en los análisis.')).toBeVisible()

  await owner.goto(`${company}/miembros`)
  await owner.getByRole('checkbox', { name: SETTING }).uncheck()
  await expect(owner.getByText('Los analistas ya no pueden importar.')).toBeVisible()

  await analyst.reload()
  await expect(analyst.getByRole('region', { name: 'Estado de la carga' })).toBeVisible()
  await expect(importLink(analyst)).toHaveCount(0)
  await expect(analyst.getByRole('link', { name: 'Importar otro archivo' })).toHaveCount(0)

  // Deja la empresa como estaba: solo Ana.
  await owner.getByRole('button', { name: `Quitar a ${bruno.display_name}` }).click()
  await owner.getByRole('dialog').getByRole('button', { name: 'Quitar de la empresa' }).click()
  await expect(owner.getByText(`${bruno.display_name} ya no es miembro de la empresa.`)).toBeVisible()
})
