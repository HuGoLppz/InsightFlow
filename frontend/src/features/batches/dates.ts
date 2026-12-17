/**
 * El día (2011-12-09) en que cae un instante de la API, en la zona horaria de la
 * empresa. Así se comparan las fechas de una carga con un periodo del panel.
 */
export function localDay(iso: string, timeZone: string): string {
  // en-CA escribe las fechas como aaaa-mm-dd.
  return new Intl.DateTimeFormat('en-CA', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
  }).format(new Date(iso))
}
