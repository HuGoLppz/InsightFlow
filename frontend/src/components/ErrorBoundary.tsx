/**
 * Lo que se ve si una pantalla falla al dibujarse. Sin esto, React quita toda la página y
 * queda en blanco. También cubre un trozo de la aplicación que no se puede descargar, como
 * un gráfico después de publicar una versión nueva: al recargar se arregla.
 *
 * Tiene que ser una clase: React no ofrece otra forma de recoger estos errores.
 */

import { Component, type ReactNode } from 'react'
import { t } from '../i18n'

type Props = {
  children: ReactNode
  /** Cuando cambia, se vuelve a intentar: por ejemplo, al ir a otra dirección. */
  resetKey?: string
}

type State = { failed: boolean, resetKey?: string }

export class ErrorBoundary extends Component<Props, State> {
  state: State = { failed: false, resetKey: this.props.resetKey }

  static getDerivedStateFromError(): Partial<State> {
    return { failed: true }
  }

  static getDerivedStateFromProps({ resetKey }: Props, state: State): State | null {
    return resetKey === state.resetKey ? null : { failed: false, resetKey }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div role="alert" className="screen-message">
        <h1>{t('Esta página no se puede mostrar')}</h1>
        <p>{t('Ha ocurrido un error inesperado al dibujarla. Tus datos no han cambiado.')}</p>
        <button type="button" className="btn btn-primary" onClick={() => window.location.reload()}>
          {t('Recargar la página')}
        </button>
        <a href="/">{t('Ir al inicio')}</a>
      </div>
    )
  }
}
