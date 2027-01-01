/**
 * Tiendas de internet conectadas (D141): los pedidos llegan solos una vez al día. Las conectan el
 * propietario y los administradores. La clave se guarda cifrada y no se vuelve a enseñar.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, ShopConnection } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { SegmentedField } from '../../components/SegmentedField'
import { SplitCard } from '../../components/SplitCard'
import { formatDate, formatDateTime } from '../../format'
import { labels, t } from '../../i18n'

type Platform = ShopConnection['platform']

const PLATFORMS: { id: Platform, label: string }[] = [
  { id: 'woocommerce', label: 'WooCommerce' }, { id: 'shopify', label: 'Shopify' },     // i18n: no
]
const NAMES: Record<Platform, string> = { woocommerce: 'WooCommerce', shopify: 'Shopify' }       // i18n: no

const PROBLEMS: Record<NonNullable<ShopConnection['problem']>, string> = labels({
  credentials: 'La tienda no acepta la clave. Crea otra y vuelve a conectarla.',
  not_found: 'En esa dirección no responde la tienda. Comprueba la dirección.',
  unreachable: 'No se ha podido llegar a la tienda. Se volverá a intentar en una hora.',
  busy: 'La tienda ha pedido esperar. Se volverá a intentar en una hora.',
  unexpected: 'La tienda ha respondido algo que no se entiende. Se volverá a intentar en una hora.',
  no_permission: 'Quien la conectó ya no puede importar en esta empresa. Conéctala otra vez.',
})

export function ConnectionsCard({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const queryKey = ['connections', company.id]
  const connections = useQuery({ queryKey, queryFn: () => api.listConnections(company.id) })
  const [removing, setRemoving] = useState<ShopConnection | null>(null)
  const refresh = () => queryClient.invalidateQueries({ queryKey })
  const fetchNow = useMutation({
    mutationFn: ({ id, everything }: { id: string, everything: boolean }) => api.fetchConnection(company.id, id, everything),
    onSuccess: refresh,
  })
  const remove = useMutation({
    mutationFn: (connection: ShopConnection) => api.disconnectShop(company.id, connection.id),
    onSuccess: () => { setRemoving(null); void refresh() },
  })
  const data = connections.data

  return (
    <SplitCard titleId="connections-title" title={t('Tienda de internet')}
               description={t('Conecta tu WooCommerce o tu Shopify y los pedidos llegarán solos una vez al día. InsightFlow solo los lee: no cambia nada en tu tienda.')}>
      <div className="stack">
        {connections.isPending && <Loading />}
        <ErrorMessage error={connections.error ?? fetchNow.error} />
        {data && !data.available && (
          <p className="muted small">{t('Esta instalación no tiene activadas las conexiones con tiendas.')}</p>
        )}
        {data && data.items.length > 0 && (
          <ul className="settings-list">
            {data.items.map((connection) => (
              <li key={connection.id} aria-label={connection.address}>
                <span className="settings-list-name">
                  {connection.address}
                  <span className="muted small settings-list-detail">
                    {NAMES[connection.platform]} · {t('pedidos desde el {date}', { date: formatDate(connection.orders_since) })} ·{' '}
                    {connection.last_ok_at
                      ? t('última vez: {date}', { date: formatDateTime(connection.last_ok_at, company.timezone) })
                      : t('todavía no ha traído nada')}
                  </span>
                  {connection.problem && <span className="small settings-list-detail">{PROBLEMS[connection.problem]}</span>}
                  {connection.waiting_batch && (
                    <span className="small settings-list-detail">
                      {t('Hay una carga suya sin terminar: hasta entonces no trae más.')}{' '}
                      <Link to={`/empresas/${company.id}/datos/cargas/${connection.waiting_batch}`}>{t('Revisar la carga')}</Link>
                    </span>
                  )}
                </span>
                {connection.problem && <span className="badge badge-warn">{t('Con problemas')}</span>}
                <button type="button" className="btn btn-secondary btn-sm" disabled={fetchNow.isPending}
                        aria-label={t('Traer ahora los pedidos de {shop}', { shop: connection.address })}
                        onClick={() => fetchNow.mutate({ id: connection.id, everything: false })}>
                  {t('Traer ahora')}
                </button>
                <button type="button" className="btn btn-secondary btn-sm"
                        aria-label={t('Desconectar {shop}', { shop: connection.address })}
                        onClick={() => { remove.reset(); setRemoving(connection) }}>
                  {t('Desconectar')}
                </button>
              </li>
            ))}
          </ul>
        )}
        {fetchNow.isSuccess && <p role="status" className="notice">{t('Apuntado: los pedidos llegarán en unos minutos.')}</p>}
        {data?.available && <ConnectForm company={company} onConnected={refresh} />}
      </div>
      {removing && (
        <ConfirmDialog title={t('¿Desconectar {shop}?', { shop: removing.address })} confirmLabel={t('Desconectar')}
                       busy={remove.isPending} error={remove.error} onCancel={() => setRemoving(null)}
                       onConfirm={() => remove.mutate(removing)}>
          <p>{t('Dejarán de llegar sus pedidos y se olvida su clave. Las ventas que ya se trajeron se quedan. Borra también la clave en tu tienda.')}</p>
        </ConfirmDialog>
      )}
    </SplitCard>
  )
}

function daysAgo(days: number) {
  const day = new Date()
  day.setDate(day.getDate() - days)
  return day.toLocaleDateString('sv')         // AAAA-MM-DD, con la fecha de aquí.
}

function ConnectForm({ company, onConnected }: { company: Company, onConnected: () => void }) {
  const api = useApi()
  const [platform, setPlatform] = useState<Platform>('woocommerce')
  const [address, setAddress] = useState('')
  const [key, setKey] = useState('')
  const [secret, setSecret] = useState('')
  const [since, setSince] = useState(() => daysAgo(365))
  const woo = platform === 'woocommerce'
  const connect = useMutation({
    mutationFn: () => api.connectShop(company.id, { platform, address, key, secret, orders_since: since }),
    onSuccess: () => {
      setAddress('')
      setKey('')
      setSecret('')
      onConnected()
    },
  })

  function choose(next: Platform) {
    setPlatform(next)
    setSince(daysAgo(next === 'shopify' ? 59 : 365))
    connect.reset()
  }
  function submit(event: FormEvent) {
    event.preventDefault()
    connect.mutate()
  }

  return (
    <form onSubmit={submit} className="stack" autoComplete="off">
      <SegmentedField label={t('Tipo de tienda')} options={PLATFORMS} value={platform} onChange={choose} />
      <details className="disclosure">
        <summary>{t('De dónde saco la clave')}</summary>
        {woo ? (
          <ol>
            <li>{t('En tu WordPress, entra en WooCommerce › Ajustes › Avanzado › API REST y pulsa «Añadir clave».')}</li>
            <li>{t('En permisos, elige «Lectura». Con eso basta y la clave no podrá cambiar nada.')}</li>
            <li>{t('Copia aquí la clave de cliente (empieza por ck_) y el secreto (empieza por cs_).')}</li>
          </ol>
        ) : (
          <ol>
            <li>{t('En el panel de desarrolladores de Shopify, crea una aplicación para tu tienda.')}</li>
            <li>{t('Dale solo el permiso de leer pedidos (read_orders), publícala e instálala en tu tienda.')}</li>
            <li>{t('Copia aquí su identificador de cliente y su secreto.')}</li>
            <li>{t('Con ese permiso, Shopify solo da los pedidos de los últimos 60 días. Los anteriores, impórtalos una vez con un archivo.')}</li>
          </ol>
        )}
      </details>
      <div className="field">
        <label htmlFor="shop-address">{t('Dirección de la tienda')}</label>
        <input id="shop-address" className="input" value={address} required maxLength={300} inputMode="url"
               placeholder={woo ? 'https://mitienda.com' : 'mitienda.myshopify.com'} onChange={(e) => setAddress(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="shop-key">{woo ? t('Clave de cliente') : t('Identificador de cliente')}</label>
        <input id="shop-key" className="input" value={key} required maxLength={500} autoComplete="off" spellCheck={false}
               onChange={(e) => setKey(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="shop-secret">{t('Secreto')}</label>
        <input id="shop-secret" type="password" className="input" value={secret} required maxLength={500}
               autoComplete="new-password" onChange={(e) => setSecret(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="shop-since">{t('Traer los pedidos desde')}</label>
        <input id="shop-since" type="date" className="input" value={since} required max={daysAgo(0)}
               aria-describedby="shop-since-hint" onChange={(e) => setSince(e.target.value)} />
        <span id="shop-since-hint" className="field-hint">
          {t('Si ya has importado pedidos de esta tienda con un archivo, empieza el día siguiente al último: así no se cuentan dos veces.')}
        </span>
      </div>
      <ErrorMessage error={connect.error} />
      {connect.isSuccess && (
        <p role="status" className="notice">{t('Tienda conectada. Los primeros pedidos llegarán en unos minutos y tendrás que confirmarlos tú; después, los que no tengan nada raro se confirman solos.')}</p>
      )}
      <div>
        <button type="submit" className="btn btn-primary" disabled={connect.isPending}>{t('Conectar la tienda')}</button>
      </div>
    </form>
  )
}
