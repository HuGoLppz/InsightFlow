/**
 * Recuperar la contraseña con el enlace del correo (D60), cambiarla, y borrar una
 * empresa y recuperarla (D61), de punta a punta. Bruno termina con su contraseña de
 * siempre: otras pruebas entran con ella.
 */

import { expect, test } from '@playwright/test'
import { bruno, freshPage, lastMailTo, logIn, openAccount, seed } from './helpers.ts'

const temporary = 'otra-clave-para-las-pruebas'

test('quien olvida la contraseña elige otra con el enlace del correo', async ({ page, browser }) => {
  // Una sesión abierta en otro navegador, que se cerrará.
  const other = await freshPage(browser)
  await logIn(other, bruno)
  await expect(other.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()

  await page.goto('/entrar')
  await page.getByRole('link', { name: 'He olvidado mi contraseña' }).click()
  await page.getByLabel('Email').fill(bruno.email)
  await page.getByRole('button', { name: 'Enviar el enlace' }).click()
  await expect(page.getByRole('heading', { name: 'Revisa tu correo' })).toBeVisible()

  await expect.poll(() => lastMailTo(bruno.email)).toContain('/restablecer#')
  const link = lastMailTo(bruno.email).match(/http\S+\/restablecer#[\w-]+/)![0]
  const useLink = async (password: string) => {
    await page.goto('about:blank')
    await page.goto(link)
    await page.getByLabel('Contraseña nueva', { exact: true }).fill(password)
    await page.getByLabel('Repite la contraseña nueva').fill(password)
    await page.getByRole('button', { name: 'Cambiar contraseña' }).click()
  }
  await useLink(temporary)
  await expect(page.getByRole('heading', { name: 'Contraseña cambiada' })).toBeVisible()
  await other.goto('/entrar')   // con la sesión abierta, llevaría a sus empresas
  await expect(other.getByRole('heading', { name: 'Inicia sesión' })).toBeVisible()
  await other.context().close()

  // El enlace no sirve dos veces.
  await useLink('una-tercera-clave-cualquiera')
  await expect(page.getByRole('alert')).toContainText('ya se ha usado')

  // Entra con la nueva y vuelve a poner la de siempre desde la aplicación.
  await logIn(page, bruno, temporary)
  await page.getByRole('link', { name: /Otra tienda/ }).click()
  await openAccount(page, bruno.company.name)
  await page.getByRole('button', { name: 'Cambiar contraseña' }).click()
  const dialog = page.getByRole('dialog', { name: 'Cambiar la contraseña' })
  await dialog.getByLabel('Contraseña actual').fill(temporary)
  await dialog.getByLabel('Contraseña nueva', { exact: true }).fill(seed.password)
  await dialog.getByLabel('Repite la contraseña nueva').fill(seed.password)
  await dialog.getByRole('button', { name: 'Cambiar contraseña' }).click()
  await expect(page.getByText('Contraseña cambiada. Se han cerrado tus otras sesiones.')).toBeVisible()
})

test('una empresa borrada se cierra al momento y se puede recuperar', async ({ page }) => {
  const name = 'Empresa de usar y tirar'
  await logIn(page, bruno)
  await page.getByLabel('Nombre', { exact: true }).fill(name)
  await page.getByRole('button', { name: 'Crear empresa' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Hoy' })).toBeVisible()
  const address = page.url()

  const remove = async (password: string) => {
    const dialog = page.getByRole('dialog')
    await dialog.getByLabel(`Escribe «${name}» para confirmar`).fill(name)
    await dialog.getByLabel('Tu contraseña').fill(password)
    await dialog.getByRole('button', { name: 'Borrar la empresa' }).click()
  }
  await page.getByRole('link', { name: 'Ajustes' }).click()
  await page.getByRole('button', { name: 'Borrar la empresa…' }).click()
  await remove('no-es-la-contraseña')
  await expect(page.getByRole('dialog').getByRole('alert')).toBeVisible()
  await remove(seed.password)

  const pending = page.getByRole('region', { name: 'Empresas que se van a borrar' })
  await expect(pending).toContainText(name)
  await page.goto(address)
  await expect(page.getByText('Esta empresa no existe o no tienes acceso a ella.')).toBeVisible()

  await page.goto('/')
  await pending.getByRole('button', { name: `Recuperar ${name}` }).click()
  await page.getByRole('link', { name: new RegExp(name) }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Hoy' })).toBeVisible()

  // Se vuelve a borrar, para no dejarla a las pruebas siguientes.
  await page.getByRole('link', { name: 'Ajustes' }).click()
  await page.getByRole('button', { name: 'Borrar la empresa…' }).click()
  await remove(seed.password)
  await expect(pending).toContainText(name)
})
