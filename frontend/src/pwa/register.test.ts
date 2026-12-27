import { describe, expect, it, vi } from 'vitest'
import { registerServiceWorker } from './register'

describe('registro del service worker (D117)', () => {
  it('solo en la versión compilada', () => {
    const register = vi.fn(async () => undefined)
    const serviceWorker = { register } as unknown as ServiceWorkerContainer

    registerServiceWorker(false, serviceWorker)
    expect(register).not.toHaveBeenCalled()

    registerServiceWorker(true, serviceWorker)
    expect(register).toHaveBeenCalledWith('/sw.js', { updateViaCache: 'none' })
  })

  it('sin soporte en el navegador no hace nada', () => {
    expect(() => registerServiceWorker(true, undefined)).not.toThrow()
  })
})
