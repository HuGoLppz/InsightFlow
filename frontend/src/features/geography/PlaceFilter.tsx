/**
 * El filtro por país y región del panel, «Clientes» y «Productos» (InsightFlow.md §7.3, D67).
 * La región solo aparece al elegir un país que las tenga.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { countryFromKey, formatCountry } from '../../format'
import type { Period } from '../panel/period'
import type { Place } from './usePlace'
import './Analysis.css'

const countryName = (key: string) => formatCountry(countryFromKey(key))
const byName = (a: { name: string }, b: { name: string }) => a.name.localeCompare(b.name, 'es')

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
    .map((r) => [r.key, r.region ?? 'Sin región'] as const)) ?? [])
}

function regionName(key: string, names: Map<string, string>): string {
  return names.get(key) ?? (key === 'none' ? 'Sin región' : key.replace(/^label:/, ''))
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
        <label htmlFor="place-country">País</label>
        <select id="place-country" className="select" value={value.country ?? ''}
                onChange={(e) => onChange({ country: e.target.value || undefined })}>
          <option value="">Todos los países</option>
          {countryOptions.map(({ key, name }) => <option key={key} value={key}>{name}</option>)}
        </select>
      </div>
      {value.country && hasRegions && (
        <div className="field">
          <label htmlFor="place-region">Región</label>
          <select id="place-region" className="select" value={value.region ?? ''}
                  onChange={(e) => onChange({ country: value.country, region: e.target.value || undefined })}>
            <option value="">Todas las regiones</option>
            {regionOptions.map(({ key, name }) => <option key={key} value={key}>{name}</option>)}
          </select>
        </div>
      )}
    </>
  )
}

/** « · Solo Madrid (España)», junto al periodo; nada si no hay filtro. */
export function PlaceSummary({ company, period, place }: { company: Company, period: Period, place: Place }) {
  const regions = useRegionNames(company, period, place.region && place.country)
  if (!place.country) return null
  const country = countryName(place.country)
  return (
    <span className="muted"> · Solo {place.region ? `${regionName(place.region, regions)} (${country})` : country}</span>
  )
}
