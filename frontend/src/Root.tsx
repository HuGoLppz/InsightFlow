/**
 * La raíz de las rutas: casi todo pide sesión (D33), salvo aceptar una invitación,
 * que abre quien todavía no tiene cuenta (D44), recuperar la contraseña (D60), crear una
 * cuenta (D94) y la página de presentación, que es lo que ve en «/» quien no ha entrado (T53).
 *
 * La presentación y la aplicación se cargan por separado: quien viene a ver qué es no se
 * descarga la aplicación, ni al revés.
 */

import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router'
import { AuthGate } from './features/auth/AuthGate'
import { ForgotPasswordPage, ResetPasswordPage } from './features/auth/RecoverPages'
import { useSignupOpen } from './features/auth/signup'
import { ConfirmSignupPage, SignupPage } from './features/auth/SignupPages'
import { PublicHelpPage } from './features/help/HelpPage'
import { InvitationPage } from './features/invitations/InvitationPage'
import { UnsubscribePage } from './features/report/UnsubscribePage'
import { needWords, t, useLanguage } from './i18n'

// Con los textos de la aplicación en el idioma que haga falta (D119).
const App = lazy(async () => (await Promise.all([import('./App'), needWords('app')]))[0])
// La presentación conserva su letra y sus colores (T58).
const LandingPage = lazy(async () => {
  const [page] = await Promise.all([import('./landing/LandingPage'), import('@fontsource-variable/inter'),
                                    import('./landing-theme.css')])
  return { default: page.LandingPage }
})

export function Root() {
  useLanguage()    // Al cambiarlo, se vuelve a dibujar todo, sin perder lo que se estaba escribiendo.
  return (
    <Routes>
      <Route path="/invitacion" element={<InvitationPage />} />
      <Route path="/olvide" element={<ForgotPasswordPage />} />
      <Route path="/restablecer" element={<ResetPasswordPage />} />
      <Route path="/crear-cuenta" element={<SignupPage />} />
      <Route path="/confirmar-cuenta" element={<ConfirmSignupPage />} />
      <Route path="/baja-informe" element={<UnsubscribePage />} />
      <Route path="/ayuda" element={<PublicHelpPage />} />
      <Route path="*" element={
        <AuthGate welcome={<Welcome />}>
          <Suspense fallback={<p className="screen-message muted">{t('Cargando…')}</p>}><App /></Suspense>
        </AuthGate>
      } />
    </Routes>
  )
}

/** La presentación no llama a la API: lo único que cambia con ella, si hay registro, se lo da esta línea. */
function Welcome() {
  const signupOpen = useSignupOpen()
  return <Suspense fallback={null}><LandingPage signupOpen={signupOpen} /></Suspense>
}
