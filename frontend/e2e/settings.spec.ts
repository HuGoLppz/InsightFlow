/**
 * Los ajustes de la empresa (D53) de punta a punta: cambiar el nombre y la zona
 * horaria. Al terminar, la empresa queda como estaba, porque wizard.spec.ts, que va
 * después, la busca por su nombre.
 */

import { expect, test } from '@playwright/test'
import { ana, logInToCompany, openAccount, openScreen } from './helpers.ts'

test('la propietaria cambia el nombre y la zona horaria, y siguen al recargar', async ({ page }) => {
  await logInToCompany(page, ana)
  await openScreen(page, 'Ajustes')

  const change = async (name: string, timezone: string) => {
    await page.getByLabel('Nombre', { exact: true }).fill(name)
    await page.getByLabel('Zona horaria (nombre IANA)').fill(timezone)
    await page.getByRole('button', { name: 'Guardar los cambios' }).click()
  }

  // Una zona que no existe: la API la rechaza y no cambia nada, tampoco el nombre.
  await change('Tienda renombrada', 'Marte/Olimpo')
  await expect(page.getByRole('alert')).toContainText('Zona horaria desconocida: Marte/Olimpo')

  await change('Tienda renombrada', 'Atlantic/Canary')
  await expect(page.getByText('Cambios guardados.')).toBeVisible()
  await page.reload()
  const account = await openAccount(page, 'Tienda renombrada')
  await expect(account.getByText('Propietario · Atlantic/Canary')).toBeVisible()
  await page.keyboard.press('Escape')

  await change(ana.company.name, ana.company.timezone)
  await expect(page.getByText('Cambios guardados.')).toBeVisible()
  await expect(page.getByRole('banner').getByRole('button', { name: ana.company.name, exact: true })).toBeVisible()
})
