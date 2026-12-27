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
import { Faq } from './sections/Faq'
import { Footer } from './sections/Footer'
import { Header } from './sections/Header'
import { Hero } from './sections/Hero'
import { Importing } from './sections/Importing'
import { Team } from './sections/Team'

/** A quién se le pide una demo. Se configura en `.env` y queda a la vista en la página. */
const CONTACT_EMAIL: string | null = import.meta.env.VITE_CONTACT_EMAIL?.trim() || null

export function LandingPage({ contactEmail = CONTACT_EMAIL }: { contactEmail?: string | null }) {
  return (
    <div className="landing">
      <a href="#contenido" className="skip-link">Saltar al contenido</a>
      <Header contactEmail={contactEmail} />
      {/* El orden de la página: para mover, quitar o añadir una sección, se hace aquí. */}
      <main id="contenido">
        <Hero contactEmail={contactEmail} />
        <Importing />
        <Analysis />
        <Team />
        <Faq />
        <Closing contactEmail={contactEmail} />
      </main>
      <Footer />
    </div>
  )
}
