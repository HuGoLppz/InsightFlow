/**
 * El logo de InsightFlow, «Confluencia» (T52): varias corrientes de datos que se juntan en
 * una. Toma el color del texto, así que quien lo usa decide el azul o el blanco.
 */

// Con los canales más anchos, para que no se cierren a 16-28 px. Es el de `favicon.svg`.
const SMALL = 'M3.38 6.16A16 16 0 1 1 3.38 25.84C11.96 24.26 13.59 19.07 24.29 19.07A.5.5 0 0 0 24.29 18.07'
  + 'C11.88 18.07 10.9 20.67.83 21.09A16 16 0 0 1 .83 10.91C10.9 11.33 11.88 13.93 24.29 13.93'
  + 'A.5.5 0 0 0 24.29 12.93C13.59 12.93 11.96 7.74 3.38 6.16Z'
// El original, con los canales acabados en punta.
const LARGE = 'M3.12 6.5A16 16 0 1 1 3.12 25.5C12.95 23.99 14.5 18.29 26.29 18.29C12.49 18.29 11.38 21.06.98 21.51'
  + 'A16 16 0 0 1 .98 10.49C11.38 10.94 12.49 13.71 26.29 13.71C14.5 13.71 12.95 8.01 3.12 6.5Z'

export function BrandMark({ large = false }: { large?: boolean }) {
  return (
    <svg className="brand-mark" width={28} height={28} viewBox="0 0 32 32" fill="currentColor" aria-hidden="true">
      <path d={large ? LARGE : SMALL} />
    </svg>
  )
}
