/**
 * La raíz de las rutas: casi todo pide sesión (D33), salvo aceptar una invitación,
 * que abre quien todavía no tiene cuenta (D44), y recuperar la contraseña (D60).
 */

import { Route, Routes } from 'react-router'
import App from './App'
import { AuthGate } from './features/auth/AuthGate'
import { ForgotPasswordPage, ResetPasswordPage } from './features/auth/RecoverPages'
import { InvitationPage } from './features/invitations/InvitationPage'

export function Root() {
  return (
    <Routes>
      <Route path="/invitacion" element={<InvitationPage />} />
      <Route path="/olvide" element={<ForgotPasswordPage />} />
      <Route path="/restablecer" element={<ResetPasswordPage />} />
      <Route path="*" element={<AuthGate><App /></AuthGate>} />
    </Routes>
  )
}
