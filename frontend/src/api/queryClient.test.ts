import { describe, expect, it } from 'vitest'
import { ApiError } from './client'
import { createQueryClient } from './queryClient'

/** Cuántas veces se pide algo que siempre falla con ese error. */
async function attempts(error: Error): Promise<number> {
  let calls = 0
  await createQueryClient().fetchQuery({
    queryKey: ['x'],
    retryDelay: 0,
    queryFn: () => { calls += 1; throw error },
  }).catch(() => {})
  return calls
}

describe('reintentos', () => {
  it.each([400, 401, 403, 404, 409, 422, 429])('un %i es la respuesta: no se vuelve a pedir', async (status) => {
    expect(await attempts(new ApiError(status, 'no'))).toBe(1)
  })

  it.each([0, 500, 503])('un fallo pasajero (%i) se reintenta tres veces', async (status) => {
    expect(await attempts(new ApiError(status, 'no'))).toBe(4)
  })
})
