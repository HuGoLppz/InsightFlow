/**
 * Instalable en el móvil (D117): el service worker solo se registra en la versión compilada.
 * `updateViaCache: 'none'` hace que el navegador pida siempre `sw.js` a la red.
 */

export function registerServiceWorker(production: boolean,
                                      serviceWorker: ServiceWorkerContainer | undefined): void {
  if (!production || !serviceWorker) return
  // Si falla, la aplicación funciona igual: solo no hay página «Sin conexión».
  serviceWorker.register('/sw.js', { updateViaCache: 'none' })?.catch(() => {})
}
