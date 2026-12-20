/**
 * La raíz de las rutas: casi todo pide sesión (D33), salvo la página para aceptar
 * una invitación, que abre quien todavía no tiene cuenta (D44).
 */

import { Route, Routes } from 'react-router'
import App from './App'
import { AuthGate } from './features/auth/AuthGate'
import { InvitationPage } from './features/invitations/InvitationPage'

export function Root() {
  return (
    <Routes>
      <Route path="/invitacion" element={<InvitationPage />} />
      <Route path="*" element={<AuthGate><App /></AuthGate>} />
    </Routes>
  )
}
