/**
 * Los ajustes de la empresa (D53) de punta a punta: cambiar el nombre y la zona
 * horaria. Al terminar, la empresa queda como estaba, porque wizard.spec.ts, que va
 * después, la busca por su nombre.
 */

import { expect, test } from '@playwright/test'
import { ana, logInToCompany } from './helpers.ts'

test('la propietaria cambia el nombre y la zona horaria, y siguen al recargar', async ({ page }) => {
  await logInToCompany(page, ana)
  const link = page.getByRole('navigation', { name: 'Secciones' }).getByRole('link', { name: 'Ajustes' })
  await link.click()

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
  const sidebar = page.getByRole('complementary')
  await expect(sidebar.getByText('Tienda renombrada', { exact: true })).toBeVisible()
  await expect(sidebar.getByText('Propietario · Atlantic/Canary')).toBeVisible()

  await change(ana.company.name, ana.company.timezone)
  await expect(page.getByText('Cambios guardados.')).toBeVisible()
  await expect(sidebar.getByText(ana.company.name, { exact: true })).toBeVisible()
})
