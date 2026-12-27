/**
 * El filtro de los análisis: país y región (InsightFlow.md §7.3, D67), y tienda, canal,
 * vendedor, proveedor, marca y forma de pago (D80, D105 y D106). La región solo aparece al elegir un país que las
 * tenga; los demás, si hay datos.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { compareText, countryFromKey, formatCountry } from '../../format'
import { DIMENSIONS, originName } from '../origins/dimensions'
import { useOriginValues } from '../origins/useOriginValues'
import type { Period } from '../panel/period'
import type { Place } from './usePlace'
import './Analysis.css'
import { t } from '../../i18n'

const countryName = (key: string) => formatCountry(countryFromKey(key))
const byName = (a: { name: string }, b: { name: string }) => compareText(a.name, b.name)

/** Los nombres de las regiones de un país en el periodo, por su clave. */
function useRegionNames(company: Company, period: Period, country: string | undefined): Map<string, string> {
  const api = useApi()
  const regions = useQuery({
    queryKey: ['regions', company.id, period.from, period.to],
    queryFn: () => api.listRegions(company.id, period),
    enabled: country !== undefined,
    placeholderData: keepPreviousData,
  })
  return new Map(regions.data?.by_currency.flatMap((block) => block.regions
    .filter((r) => r.country_key === country)
    .map((r) => [r.key, r.region ?? t('Sin región')] as const)) ?? [])
}

function regionName(key: string, names: Map<string, string>): string {
  return names.get(key) ?? (key === 'none' ? t('Sin región') : key.replace(/^label:/, ''))
}

export function PlaceFilter({ company, period, value, onChange }: {
  company: Company, period: Period, value: Place, onChange: (place: Place) => void,
}) {
  const api = useApi()
  const countries = useQuery({
    queryKey: ['countries', company.id, period.from, period.to],
    queryFn: () => api.listCountries(company.id, period),
    placeholderData: keepPreviousData,
  })
  const regions = useRegionNames(company, period, value.country)

  // Los que tienen ventas en el periodo, de todas las monedas, y el elegido aunque no las tenga.
  const keys = new Set(countries.data?.by_currency.flatMap((b) => b.countries.map((c) => c.key)) ?? [])
  if (value.country) keys.add(value.country)
  const countryOptions = [...keys].map((key) => ({ key, name: countryName(key) })).sort(byName)
  const regionKeys = new Set(regions.keys())
  if (value.region) regionKeys.add(value.region)
  const regionOptions = [...regionKeys].map((key) => ({ key, name: regionName(key, regions) })).sort(byName)
  const hasRegions = value.region !== undefined || regionOptions.some(({ key }) => key !== 'none')

  return (
    <>
      <div className="field">
        <label htmlFor="place-country">{t('País')}</label>
        <select id="place-country" className="select" value={value.country ?? ''}
                onChange={(e) => onChange({ ...value, country: e.target.value || undefined, region: undefined })}>
          <option value="">{t('Todos los países')}</option>
          {countryOptions.map(({ key, name }) => <option key={key} value={key}>{name}</option>)}
        </select>
      </div>
      {value.country && hasRegions && (
        <div className="field">
          <label htmlFor="place-region">{t('Región')}</label>
          <select id="place-region" className="select" value={value.region ?? ''}
                  onChange={(e) => onChange({ ...value, region: e.target.value || undefined })}>
            <option value="">{t('Todas las regiones')}</option>
            {regionOptions.map(({ key, name }) => <option key={key} value={key}>{name}</option>)}
          </select>
        </div>
      )}
      <OriginFilters company={company} value={value} onChange={onChange} />
    </>
  )
}

/** Un selector por cada dato que tenga la empresa (y el elegido en la dirección). */
function OriginFilters({ company, value, onChange }: {
  company: Company, value: Place, onChange: (place: Place) => void,
}) {
  const found = useOriginValues(company).data?.dimensions ?? []
  return (
    <>
      {DIMENSIONS.map((info) => {
        const values = found.find((d) => d.dimension === info.id)?.values ?? []
        const chosen = value[info.id]
        if (values.length === 0 && !chosen) return null
        const options = values.map((v) => ({ key: v.key, name: originName(info, v.key, v.name) }))
        if (chosen && !options.some((o) => o.key === chosen)) {
          options.push({ key: chosen, name: originName(info, chosen, null) })
        }
        return (
          <div key={info.id} className="field">
            <label htmlFor={`place-${info.id}`}>{info.label}</label>
            <select id={`place-${info.id}`} className="select" value={chosen ?? ''}
                    onChange={(e) => onChange({ ...value, [info.id]: e.target.value || undefined })}>
              <option value="">{info.all}</option>
              {options.map(({ key, name }) => <option key={key} value={key}>{name}</option>)}
            </select>
          </div>
        )
      })}
    </>
  )
}

/** « · Solo Madrid (España) · Tienda: Centro», junto al periodo; nada si no hay filtro. */
export function PlaceSummary({ company, period, place }: { company: Company, period: Period, place: Place }) {
  const regions = useRegionNames(company, period, place.region && place.country)
  const found = useOriginValues(company).data?.dimensions ?? []
  const parts: string[] = []
  if (place.country) {
    const country = countryName(place.country)
    parts.push(place.region ? `${regionName(place.region, regions)} (${country})` : country)
  }
  for (const info of DIMENSIONS) {
    const key = place[info.id]
    if (!key) continue
    const name = found.find((d) => d.dimension === info.id)?.values.find((v) => v.key === key)?.name
    parts.push(`${info.label}: ${originName(info, key, name)}`)
  }
  if (parts.length === 0) return null
  return <span className="muted"> · {t('Solo {list}', { list: parts.join(' · ') })}</span>
}
