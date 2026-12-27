/** Guarda en el equipo un archivo que ha hecho la API. */
export function saveFile(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  // Al momento, algunos navegadores aún no han empezado a leerlo.
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}
