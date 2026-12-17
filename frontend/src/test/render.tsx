import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import { ApiProvider } from '../api/ApiContext'
import { createApi } from '../api/client'
import type { FakeFetch } from './fakeApi'

/**
 * Renderiza con la API sobre un `fetch` falso, una caché nueva sin reintentos y
 * un enrutador en memoria que empieza en `route`.
 */
export function renderWithApi(ui: ReactElement, fetch: FakeFetch, { route = '/' } = {}) {
  const api = createApi({ baseUrl: 'http://api.test', fetch })
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <ApiProvider api={api}>
        <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
      </ApiProvider>
    </QueryClientProvider>,
  )
}
