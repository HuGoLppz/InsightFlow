/** Sin conexión, las consultas esperan sin fallar: hay que decirlo, o la página parece colgada (D135). */

import { onlineManager } from '@tanstack/react-query'
import { useSyncExternalStore } from 'react'
import { t } from '../i18n'

const subscribe = (onChange: () => void) => onlineManager.subscribe(onChange)

export function OfflineNotice() {
  const online = useSyncExternalStore(subscribe, () => onlineManager.isOnline())
  if (online) return null
  return (
    <div role="status" className="offline-notice">
      <p>{t('Sin conexión a internet. Lo que falta por cargar seguirá solo cuando vuelva.')}</p>
    </div>
  )
}
