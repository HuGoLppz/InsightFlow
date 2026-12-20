import '@fontsource-variable/inter'
import './app.css'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { ApiProvider } from './api/ApiContext'
import { createApi } from './api/client'
import { Root } from './Root'

// En desarrollo, /api pasa por el proxy de Vite hasta la API (vite.config.ts).
const api = createApi({ baseUrl: import.meta.env.VITE_API_URL ?? '/api' })
const queryClient = new QueryClient()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ApiProvider api={api}>
        <BrowserRouter>
          <Root />
        </BrowserRouter>
      </ApiProvider>
    </QueryClientProvider>
  </StrictMode>,
)
