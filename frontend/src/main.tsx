import '@fontsource-variable/sofia-sans'
import './app.css'
import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { ApiProvider } from './api/ApiContext'
import { createApi } from './api/client'
import { createQueryClient } from './api/queryClient'
import { ErrorBoundary } from './components/ErrorBoundary'
import { registerServiceWorker } from './pwa/register'
import { followLanguage } from './i18n/document'
import { startLanguage } from './i18n'
import { Root } from './Root'

// En desarrollo, /api pasa por el proxy de Vite hasta la API (vite.config.ts).
const api = createApi({ baseUrl: import.meta.env.VITE_API_URL ?? '/api' })
const queryClient = createQueryClient()
registerServiceWorker(import.meta.env.PROD, navigator.serviceWorker)

// El español no espera a nada; los otros, a sus textos: así no se ve pasar la página en español.
void startLanguage().then(() => {
  followLanguage()
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <ApiProvider api={api}>
          <BrowserRouter>
            <ErrorBoundary>
              <Root />
            </ErrorBoundary>
          </BrowserRouter>
        </ApiProvider>
      </QueryClientProvider>
    </StrictMode>,
  )
})
