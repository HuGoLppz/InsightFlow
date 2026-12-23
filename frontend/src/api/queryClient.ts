/** La caché de la aplicación y cuándo se repite una petición que falla. */

import { QueryClient } from '@tanstack/react-query'
import { ApiError } from './client'

const MAX_RETRIES = 3

/**
 * Se reintenta lo que puede ser pasajero: la conexión y los fallos del servidor (5xx). Un
 * 4xx es la respuesta: sin permiso, no existe, la sesión ha caducado… Repetirlo solo
 * retrasaba unos 7 segundos el mensaje o el login.
 */
function shouldRetry(failures: number, error: Error): boolean {
  const final = error instanceof ApiError && error.status >= 400 && error.status < 500
  return !final && failures < MAX_RETRIES
}

/** `retryDelay` es para los tests: sin él, la espera entre intentos crece (1, 2 y 4 segundos). */
export function createQueryClient({ retryDelay }: { retryDelay?: number } = {}): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { retry: shouldRetry, ...(retryDelay === undefined ? {} : { retryDelay }) } },
  })
}
