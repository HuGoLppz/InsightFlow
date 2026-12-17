import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { ApiProvider } from '../api/ApiContext'
import { createApi } from '../api/client'
import type { FakeFetch } from './fakeApi'

/** Renderiza con la API sobre un `fetch` falso y una caché nueva, sin reintentos. */
export function renderWithApi(ui: ReactElement, fetch: FakeFetch) {
  const api = createApi({ baseUrl: 'http://api.test', fetch })
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <ApiProvider api={api}>{ui}</ApiProvider>
    </QueryClientProvider>,
  )
}
