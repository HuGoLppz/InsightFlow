/**
 * La página de presentación (T53): lo que ve en «/» quien no ha entrado.
 *
 * Es independiente de la aplicación: de ella solo toma los colores, la letra y los botones
 * de `app.css`, el logo y el selector de opciones. No llama a la API. Se puede rediseñar
 * entera, o sustituir, sin tocar nada más. Guía: docs/LANDING.md.
 */

import './landing.css' // la primera: cada sección puede cambiar lo común en su hoja
import { Analysis } from './sections/Analysis'
import { Closing } from './sections/Closing'
import { Extras } from './sections/Extras'
import { Faq } from './sections/Faq'
import { Footer } from './sections/Footer'
import { Header } from './sections/Header'
import { Hero } from './sections/Hero'
import { Importing } from './sections/Importing'
import { Team } from './sections/Team'
import { t } from '../i18n'

type Props = {
  contactEmail?: string | null
  /** Si cualquiera puede crearse una cuenta (D94). Lo pregunta Root. */
  signupOpen?: boolean
}

/** A quién se le pide una demo. Se configura en `.env` y queda a la vista en la página. */
const CONTACT_EMAIL: string | null = import.meta.env.VITE_CONTACT_EMAIL?.trim() || null

export function LandingPage({ contactEmail = CONTACT_EMAIL, signupOpen = false }: Props) {
  const contact = { contactEmail, signupOpen }
  return (
    <div className="landing">
      <a href="#contenido" className="skip-link">{t('Saltar al contenido')}</a>
      <Header {...contact} />
      {/* El orden de la página: para mover, quitar o añadir una sección, se hace aquí. */}
      <main id="contenido">
        <Hero {...contact} />
        <Importing />
        <Analysis />
        <Extras />
        <Team />
        <Faq signupOpen={signupOpen} />
        <Closing {...contact} />
      </main>
      <Footer />
    </div>
  )
}
