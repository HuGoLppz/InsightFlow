/** La página de presentación (T53): lo que ve quien aún no ha entrado, y cómo pasa a la aplicación. */

import { expect, test, type Page } from '@playwright/test'
import { ana, logIn } from './helpers.ts'

const title = (page: Page) => page.getByRole('heading', { level: 1, name: 'Qué vendes, a quién y dónde.' })

test('la dirección principal la enseña a quien no ha entrado, y lleva directa a la aplicación a quien sí', async ({ page }) => {
  await page.goto('/')
  await expect(title(page)).toBeVisible()
  await expect(page.getByRole('link', { name: 'Pedir una demo' }).first())
    .toHaveAttribute('href', /^mailto:hola@insightflow\.example\?subject=/)

  await page.getByRole('link', { name: 'Entrar' }).first().click()
  await expect(page).toHaveURL('/entrar')
  await expect(page.getByRole('heading', { name: 'Inicia sesión' })).toBeVisible()
  await page.getByRole('link', { name: 'InsightFlow' }).click()
  await expect(title(page)).toBeVisible()

  await logIn(page, ana)
  await expect(page.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()
  await expect(title(page)).toHaveCount(0)
})

for (const { width, colorScheme } of [
  { width: 320, colorScheme: 'light' }, { width: 768, colorScheme: 'dark' }, { width: 1280, colorScheme: 'light' },
] as const) {
  test(`a ${width} px (${colorScheme}) no se sale de la pantalla y carga sus imágenes`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 })
    await page.emulateMedia({ colorScheme })
    await page.goto('/')
    await expect(title(page)).toBeVisible()

    for (const question of await page.locator('#analisis button').all()) {
      await question.click()
      await expect(question).toHaveAttribute('aria-expanded', 'true')
      const shot = page.locator('#analisis img:visible')
      await expect(shot).toHaveCount(1)
      await shot.scrollIntoViewIfNeeded()
      await expect.poll(() => shot.evaluate((image) => (image as unknown as { naturalWidth: number }).naturalWidth))
        .toBeGreaterThan(0)
    }
    // La última pregunta: la imagen es la de este tamaño y este modo.
    expect(await page.locator('#analisis img:visible').evaluate((image) => (image as unknown as { currentSrc: string }).currentSrc))
      .toContain(`-${width < 600 ? 'phone' : 'wide'}-${colorScheme}`)

    await page.getByRole('radio', { name: 'febrero' }).check()
    await expect(page.getByRole('group', { name: 'Febrero, frente a enero' })).toBeVisible()
    expect(await page.evaluate<number>('document.documentElement.scrollWidth - document.documentElement.clientWidth'))
      .toBeLessThanOrEqual(0)
  })
}
