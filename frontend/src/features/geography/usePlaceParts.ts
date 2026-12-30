/** El lugar que filtra una pantalla, dicho con palabras: los nombres de sus claves y cada parte por separado. */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { countryFromKey, formatCountry } from '../../format'
import { t } from '../../i18n'
import { DIMENSIONS, originName } from '../origins/dimensions'
import { useOriginValues } from '../origins/useOriginValues'
import type { Period } from '../panel/period'
import type { Place } from './usePlace'

export const countryName = (key: string) => formatCountry(countryFromKey(key))

/** Los nombres de las regiones de un país en el periodo, por su clave. */
export function useRegionNames(company: Company, period: Period, country: string | undefined): Map<string, string> {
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

export function regionName(key: string, names: Map<string, string>): string {
  return names.get(key) ?? (key === 'none' ? t('Sin región') : key.replace(/^label:/, ''))
}

/** Lo que filtra ahora mismo, con su nombre y lo que queda al quitarlo. */
export function usePlaceParts(company: Company, period: Period, place: Place): { id: string, text: string, without: Place }[] {
  const regions = useRegionNames(company, period, place.region && place.country)
  const found = useOriginValues(company).data?.dimensions ?? []
  const parts: { id: string, text: string, without: Place }[] = []
  if (place.country) {
    const country = countryName(place.country)
    parts.push(place.region
      ? { id: 'region', text: `${regionName(place.region, regions)} (${country})`, without: { ...place, region: undefined } }
      : { id: 'country', text: country, without: { ...place, country: undefined } })
  }
  for (const info of DIMENSIONS) {
    const key = place[info.id]
    if (!key) continue
    const name = found.find((d) => d.dimension === info.id)?.values.find((v) => v.key === key)?.name
    parts.push({ id: info.id, text: `${info.label}: ${originName(info, key, name)}`, without: { ...place, [info.id]: undefined } })
  }
  return parts
}
