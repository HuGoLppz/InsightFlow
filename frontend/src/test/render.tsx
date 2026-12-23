import { QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import { ApiProvider } from '../api/ApiContext'
import { createApi } from '../api/client'
import { createQueryClient } from '../api/queryClient'
import type { FakeFetch } from './fakeApi'

/**
 * Renderiza con la API sobre un `fetch` falso, una caché nueva como la de la aplicación,
 * pero sin esperar entre reintentos, y un enrutador en memoria que empieza en `route`, con
 * `state` si se da (como el que deja un enlace con `state`).
 */
export function renderWithApi(ui: ReactElement, fetch: FakeFetch,
                              { route = '/', state }: { route?: string, state?: unknown } = {}) {
  const api = createApi({ baseUrl: 'http://api.test', fetch })
  const queryClient = createQueryClient({ retryDelay: 0 })
  return render(
    <QueryClientProvider client={queryClient}>
      <ApiProvider api={api}>
        <MemoryRouter initialEntries={[state === undefined ? route : { pathname: route, state }]}>{ui}</MemoryRouter>
      </ApiProvider>
    </QueryClientProvider>,
  )
}
