/** Escribe en `sw.js` la versión publicada: al cambiar, el navegador instala el nuevo. */

export function stampVersion(source: string, version: string): string {
  return source.replace('__VERSION__', version)
}
