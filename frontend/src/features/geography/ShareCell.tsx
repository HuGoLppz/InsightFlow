import { formatPercent } from '../../format'

/** Un peso sobre el total: barra y porcentaje, o «—» si la API no lo da. */
export function ShareCell({ share }: { share: string | null }) {
  if (share === null) return <>—</>
  return (
    <span className="share-cell">
      <span className="share-track" aria-hidden="true">
        <span className="share-fill" style={{ width: `${Math.min(100, Math.max(0, Number(share)))}%` }} />
      </span>
      <span className="num">{formatPercent(share)}</span>
    </span>
  )
}
