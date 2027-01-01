/**
 * Qué pedir y cuánto (D143): lo que no llega al plazo del proveedor más un margen. El plazo de cada
 * proveedor se cambia aquí mismo. Las cuentas llegan hechas de la API.
 */

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useId, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, Reorder, ReorderSupplier } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { formatAmount, formatInteger, formatQuantity } from '../../format'
import { t, tn } from '../../i18n'
import { canExport, canImport } from '../../permissions'
import { Definitions } from '../geography/CountriesPage'
import { useProductLink } from '../products/productLink'

const FIRST = 10
const LIMITS = { margen: [0, 180, 7], cubrir: [1, 365, 30] } as const

function inRange(text: string | null, [min, max, usual]: readonly [number, number, number]) {
  const value = Number(text)
  return text && Number.isInteger(value) && value >= min && value <= max ? value : usual
}

const supplierName = (s: { name: string | null }) => s.name ?? t('Sin proveedor')

export function ReorderSection({ company, store }: { company: Company, store?: string }) {
  const api = useApi()
  const id = useId()
  const [params, setParams] = useSearchParams()
  const safety = inRange(params.get('margen'), LIMITS.margen)
  const cover = inRange(params.get('cubrir'), LIMITS.cubrir)
  const query = { safety_days: safety, cover_days: cover, store }
  const plan = useQuery({
    queryKey: ['stock', company.id, 'orders', query],
    queryFn: () => api.getReorder(company.id, query),
    placeholderData: keepPreviousData,
  })
  const [chosen, setChosen] = useState('')
  const [all, setAll] = useState(false)
  const data = plan.data
  const download = useMutation({
    mutationFn: () => api.exportReorder(company.id, { ...query, supplier: chosen || undefined }),
    onSuccess: ({ blob, filename }) => {
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 10_000)
    },
  })
  if (data && data.days_used === null) return null     // Sin ritmo de venta: ya lo dice el aviso.

  const items = data?.items.filter((item) => !chosen || item.supplier_key === chosen) ?? []
  const shown = all ? items : items.slice(0, FIRST)
  const withOrders = data?.suppliers.filter((s) => s.products > 0) ?? []

  function setDays(name: keyof typeof LIMITS, text: string) {
    if (inRange(text, LIMITS[name]) !== Number(text)) return
    setParams((old) => {
      const next = new URLSearchParams(old)
      next.set(name, text)
      return next
    }, { replace: true })
  }

  return (
    <section aria-labelledby={id} className="stack-sm">
      <h2 id={id}>{t('Qué pedir')}</h2>
      <p className="muted small">
        {t('Lo que, a su ritmo de venta, no llega al plazo del proveedor más el margen, y cuánto pedir para cubrir los días que quieras.')}
      </p>
      <ErrorMessage error={plan.error ?? download.error} />
      {plan.isPending && <Loading shape="table" />}
      {data && (
        <>
          <div className="stock-fields">
            <div className="field">
              <label htmlFor={`${id}-safety`}>{t('Margen (días)')}</label>
              <input id={`${id}-safety`} type="number" className="input" inputMode="numeric" min={0} max={180}
                     defaultValue={safety} onChange={(e) => setDays('margen', e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor={`${id}-cover`}>{t('Cubrir (días)')}</label>
              <input id={`${id}-cover`} type="number" className="input" inputMode="numeric" min={1} max={365}
                     defaultValue={cover} onChange={(e) => setDays('cubrir', e.target.value)} />
            </div>
            {withOrders.length > 1 && (
              <div className="field">
                <label htmlFor={`${id}-supplier`}>{t('Proveedor')}</label>
                <select id={`${id}-supplier`} className="select" value={chosen} onChange={(e) => setChosen(e.target.value)}>
                  <option value="">{t('Todos')}</option>
                  {withOrders.map((s) => <option key={s.key} value={s.key}>{supplierName(s)}</option>)}
                </select>
              </div>
            )}
          </div>
          {items.length === 0 ? <p className="muted">{t('Ahora no hace falta pedir nada.')}</p> : (
            <ItemsTable company={company} items={shown} busy={plan.isFetching} />
          )}
          {items.length > 0 && (
            <div className="export-buttons">
              {items.length > shown.length && (
                <button type="button" className="btn btn-secondary" onClick={() => setAll(true)}>
                  {t('Ver los {n} productos', { n: items.length })}
                </button>
              )}
              {canExport(company) && (
                <button type="button" className="btn btn-secondary" disabled={download.isPending}
                        onClick={() => download.mutate()}>
                  {t('Descargar la lista en Excel')}
                </button>
              )}
            </div>
          )}
          {data.suppliers.length > 0 && (
            <Suppliers company={company} suppliers={data.suppliers} />
          )}
          <Definitions definitions={data.definitions} names={{
            when: t('Cuándo se propone'), quantity: t('Cuánto pedir'), rate: t('Ritmo de venta'),
            sold_out: t('Agotados'), not_included: t('Lo que no tiene en cuenta'),
          }} />
        </>
      )}
    </section>
  )
}

function ItemsTable({ company, items, busy }: { company: Company, items: Reorder['items'], busy: boolean }) {
  const link = useProductLink(company)
  return (
    <div className="table-wrap">
      <table className="table table-records records-wide" aria-busy={busy}>
        <caption>{t('Productos que conviene pedir, del más urgente al menos')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('Producto')}</th>
            <th scope="col">{t('Proveedor')}</th>
            <th scope="col" className="num">{t('Existencias')}</th>
            <th scope="col" className="num">{t('Venta diaria')}</th>
            <th scope="col" className="num">{t('Días que quedan')}</th>
            <th scope="col" className="num">{t('Coste')}</th>
            <th scope="col" className="num">{t('Pedir')}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.product_ref}>
              <th scope="row" className="cell-title">
                {item.currency
                  ? <Link to={link(item.product_ref, item.product_name, item.currency)}>{item.product_name ?? item.product_ref}</Link>
                  : item.product_name ?? item.product_ref}
                <span className="muted small"> {item.product_ref}</span>
                {item.sold_out && <> <span className="badge badge-warn">{t('Agotado')}</span></>}
              </th>
              <td data-label={t('Proveedor')}>{item.supplier ?? '—'}</td>
              <td className="num" data-label={t('Existencias')}>{formatQuantity(item.quantity)}</td>
              <td className="num" data-label={t('Venta diaria')}>{formatQuantity(item.daily_units)}</td>
              <td className="num" data-label={t('Días que quedan')}>{formatQuantity(item.days_left)}</td>
              <td className="num" data-label={t('Coste')}>
                {item.cost !== null && item.currency !== null ? formatAmount(item.cost, item.currency) : '—'}
              </td>
              <td className="num cell-main"><strong>{tn('{n} unidad', '{n} unidades', { n: item.order })}</strong></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Suppliers({ company, suppliers }: { company: Company, suppliers: ReorderSupplier[] }) {
  return (
    <details className="disclosure">
      <summary>{t('Proveedores y cuánto tardan')}</summary>
      <ul className="settings-list">
        {suppliers.map((supplier) => (
          <li key={supplier.key} aria-label={supplierName(supplier)}>
            <span className="settings-list-name">
              <span className="data">{supplierName(supplier)}</span>
              <span className="muted small settings-list-detail">
                {supplier.products === 0 ? t('Nada que pedir')
                  : [tn('{n} producto', '{n} productos', { n: supplier.products }),
                     tn('{n} unidad', '{n} unidades', { n: supplier.units }),
                     ...Object.entries(supplier.cost).map(([currency, amount]) => formatAmount(amount, currency)),
                     ...(supplier.without_cost > 0 ? [t('{n} sin coste', { n: supplier.without_cost })] : [])].join(' · ')}
              </span>
            </span>
            {canImport(company)
              ? <LeadTime key={`${supplier.lead_days}-${supplier.own_lead}`} company={company} supplier={supplier} />
              : <span>{tn('{n} día', '{n} días', { n: supplier.lead_days })}</span>}
          </li>
        ))}
      </ul>
    </details>
  )
}

function LeadTime({ company, supplier }: { company: Company, supplier: ReorderSupplier }) {
  const api = useApi()
  const client = useQueryClient()
  const id = useId()
  const [days, setDays] = useState(String(supplier.lead_days))
  const save = useMutation({
    mutationFn: () => api.saveLeadTime(company.id, supplier.key, days === '' ? null : Number(days)),
    onSuccess: () => client.invalidateQueries({ queryKey: ['stock', company.id, 'orders'] }),
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }
  return (
    <form onSubmit={submit} className="lead-time">
      <label htmlFor={id} className="visually-hidden">{t('Días que tarda {name}', { name: supplierName(supplier) })}</label>
      <input id={id} type="number" className="input" inputMode="numeric" min={1} max={365} value={days}
             placeholder={formatInteger(14)} onChange={(e) => setDays(e.target.value)} />
      <span aria-hidden="true">{t('días')}</span>
      <button type="submit" className="btn btn-secondary btn-sm" disabled={save.isPending || days === String(supplier.lead_days)}>
        {t('Guardar')}
      </button>
      <ErrorMessage error={save.error} />
    </form>
  )
}
