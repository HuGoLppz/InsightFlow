/**
 * La verificación en dos pasos (D95) y la subida con una clave (D93), de principio a fin.
 *
 * El código de la aplicación del móvil se calcula aquí (RFC 6238: SHA-1, 6 cifras, 30 s) con
 * la clave que enseña la pantalla. La clave de cifrado del servidor la pone e2e_backend.py.
 */

import { expect, test, type Page } from '@playwright/test'
import { createHmac } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { dario, logIn, logInToCompany, openSessionMenu, seed, TPV_FILE } from './helpers.ts'

function totp(base32: string, step: number): string {
  const bits = [...base32].map((c) => 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'.indexOf(c).toString(2).padStart(5, '0')).join('')
  const secret = Buffer.from(bits.match(/.{8}/g)!.map((byte) => parseInt(byte, 2)))
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(step))
  const mac = createHmac('sha1', secret).update(counter).digest()
  return String((mac.readUInt32BE(mac[19] & 0x0f) & 0x7fffffff) % 1_000_000).padStart(6, '0')
}

const currentStep = () => Math.floor(Date.now() / 30_000)

/** Abre el diálogo desde el menú de quien ha entrado, que puede estar ya abierto. */
async function openTwoFactor(page: Page) {
  const button = page.getByRole('button', { name: 'Verificación en dos pasos' })
  if (!await button.isVisible()) await openSessionMenu(page, dario)
  await button.click()
  return page.getByRole('dialog', { name: 'Verificación en dos pasos' })
}

async function logOut(page: Page) {
  const button = page.getByRole('button', { name: 'Cerrar sesión' })
  if (!await button.isVisible()) await openSessionMenu(page, dario)
  await button.click()
  await expect(page.getByLabel('Contraseña')).toBeVisible()
}

test('activa la verificación en dos pasos, entra con el código y la desactiva (D95)', async ({ page }) => {
  await logInToCompany(page, dario)
  let dialog = await openTwoFactor(page)
  await dialog.getByLabel('Tu contraseña').fill('clave-equivocada')
  await dialog.getByRole('button', { name: 'Continuar' }).click()
  await expect(dialog.getByRole('alert')).toBeVisible()
  await dialog.getByLabel('Tu contraseña').fill(seed.password)
  await dialog.getByRole('button', { name: 'Continuar' }).click()

  const secret = (await dialog.locator('.secret-key').innerText()).replace(/\s/g, '')
  const enabledWith = currentStep()
  await dialog.getByLabel('Código de 6 cifras').fill(totp(secret, enabledWith))
  await dialog.getByRole('button', { name: 'Activar' }).click()
  await expect(dialog.getByRole('list', { name: 'Códigos de recuperación' }).getByRole('listitem')).toHaveCount(10)
  await dialog.getByRole('button', { name: 'Ya los he guardado' }).click()
  await expect(page.getByText('Verificación en dos pasos activada.', { exact: false })).toBeVisible()

  await logOut(page)
  await logIn(page, dario)
  // Un código no vale dos veces: el del tramo siguiente al usado, que el servidor ya admite.
  await page.getByLabel('Código de 6 cifras').fill(totp(secret, Math.max(currentStep(), enabledWith + 1)))
  await page.getByRole('form', { name: 'Segundo paso' }).getByRole('button', { name: 'Entrar' }).click()
  await page.getByRole('link', { name: /Tienda de acceso/ }).or(page.getByRole('heading', { name: 'Panel general' }))
    .first().click()

  dialog = await openTwoFactor(page)
  await dialog.getByLabel('Tu contraseña').fill(seed.password)
  await dialog.getByRole('button', { name: 'Desactivar' }).click()
  await expect(page.getByText('Verificación en dos pasos desactivada.')).toBeVisible()

  // Ya basta con la contraseña.
  await logOut(page)
  await logInToCompany(page, dario)
})

test('un programa sube un archivo con una clave y queda pendiente de revisar (D93)', async ({ page, playwright }) => {
  await logInToCompany(page, dario)
  const goTo = (name: string) => page.getByRole('navigation', { name: 'Secciones' })
    .getByRole('link', { name, exact: true }).click()

  // La clave necesita un perfil: se crea el del TPV, sin importar nada.
  await goTo('Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(TPV_FILE)
  await page.getByRole('button', { name: 'Crear el perfil «Ejemplo ficticio: TPV de tienda»' }).click()
  await expect(page.getByRole('radio', { name: 'Ejemplo ficticio: TPV de tienda' })).toBeChecked()

  await goTo('Ajustes')
  const card = page.getByRole('region', { name: 'Subida automática' })
  await card.getByLabel('Nombre de la clave').fill('Ordenador de la tienda')
  await card.getByRole('button', { name: 'Crear la clave' }).click()
  const key = await card.getByLabel('Clave nueva').inputValue()
  const url = await card.getByLabel('Dirección de subida').inputValue()

  // El programa no tiene la sesión de nadie: solo la clave.
  const program = await playwright.request.newContext()
  const upload = () => program.post(url, {
    headers: { Authorization: `Bearer ${key}` },
    multipart: { file: { name: 'subida_sola.csv', mimeType: 'text/csv', buffer: readFileSync(TPV_FILE) } },
  })
  expect((await upload()).status()).toBe(202)

  await goTo('Cargas')
  const row = page.getByRole('row', { name: /subida_sola\.csv/ })
  await expect(row).toContainText('Llegó por la clave «Ordenador de la tienda»')
  await expect(async () => {
    await page.reload()
    await expect(row).toContainText('Pendiente de revisar', { timeout: 2000 })
  }).toPass({ timeout: 30_000 })

  // Revocada, ya no sube nada.
  await goTo('Ajustes')
  await card.getByRole('button', { name: 'Revocar «Ordenador de la tienda»' }).click()
  await page.getByRole('button', { name: 'Revocar la clave' }).click()
  await expect(card.getByText('Revocada', { exact: true })).toBeVisible()
  expect((await upload()).status()).toBe(401)
  await program.dispose()
})
