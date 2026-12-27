/**
 * La raíz de las rutas: casi todo pide sesión (D33), salvo aceptar una invitación,
 * que abre quien todavía no tiene cuenta (D44), recuperar la contraseña (D60) y la página
 * de presentación, que es lo que ve en «/» quien no ha entrado (T53).
 *
 * La presentación y la aplicación se cargan por separado: quien viene a ver qué es no se
 * descarga la aplicación, ni al revés.
 */

import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router'
import { AuthGate } from './features/auth/AuthGate'
import { ForgotPasswordPage, ResetPasswordPage } from './features/auth/RecoverPages'
import { InvitationPage } from './features/invitations/InvitationPage'

const App = lazy(() => import('./App'))
const LandingPage = lazy(async () => ({ default: (await import('./landing/LandingPage')).LandingPage }))

export function Root() {
  return (
    <Routes>
      <Route path="/invitacion" element={<InvitationPage />} />
      <Route path="/olvide" element={<ForgotPasswordPage />} />
      <Route path="/restablecer" element={<ResetPasswordPage />} />
      <Route path="*" element={
        <AuthGate welcome={<Suspense fallback={null}><LandingPage /></Suspense>}>
          <Suspense fallback={<p className="screen-message muted">Cargando…</p>}><App /></Suspense>
        </AuthGate>
      } />
    </Routes>
  )
}
