import { formatPercent } from '../../format'

/**
 * Un peso sobre el total: barra y porcentaje, o «—» si la API no lo da. `most` es el peso más alto
 * de la columna: sin él, con pesos del 1 al 8 % todas las barras parecen puntos.
 */
export function ShareCell({ share, most = 100 }: { share: string | null, most?: number }) {
  if (share === null) return <>—</>
  const width = most > 0 ? Number(share) / most * 100 : 0
  return (
    <span className="share-cell">
      <span className="share-track" aria-hidden="true">
        {/* A 0, sin barra: `share-fill` tiene un ancho mínimo. */}
        {width > 0 && <span className="share-fill" style={{ width: `${Math.min(100, width)}%` }} />}
      </span>
      <span className="num">{formatPercent(share)}</span>
    </span>
  )
}
