/**
 * La cabecera de «Hoy»: cómo va el periodo, en una frase con su cifra, qué tira y qué no, y a la
 * derecha el objetivo del mes. Es siempre la misma `PageHeader`, también mientras carga, para que
 * el título no pierda el foco ni la página salte.
 */

import type { Company } from '../../api/types'
import { PageHeader } from '../../components/PageHeader'
import { asSentence } from '../../format'
import { perLanguage, t } from '../../i18n'
import { usePlaceParts } from '../geography/usePlaceParts'
import { bucketEnd } from '../panel/period'
import { Goal } from './Goal'
import { headline, movement } from './headline'
import { isMonth, useToday, type Coverage } from './useToday'

const dayAndMonth = perLanguage((which) => new Intl.DateTimeFormat(which, { day: 'numeric', month: 'long', timeZone: 'UTC' }))

export function TodayHeader({ company, coverage, opened, pending }: {
  company: Company, coverage: Coverage | null, pending: boolean,
  /** Ya está todo lo de la cabecera; hasta entonces, solo «Hoy». */
  opened: boolean,
}) {
  return (
    <PageHeader title={t('Hoy')} className={coverage || pending ? 'today-header' : ''}
                heading={coverage ? <Conclusion company={company} coverage={coverage} opened={opened} /> : undefined}>
      {coverage
        ? <><Reasons company={company} coverage={coverage} opened={opened} />{opened && <Goal company={company} coverage={coverage} />}</>
        : !pending && <p>{t('Cómo van las ventas de {name}.', { name: company.name })}</p>}
    </PageHeader>
  )
}

// Las dos piden lo suyo desde el principio, a la vez que el resto de la pantalla, y así una sola vez.
type PartProps = { company: Company, coverage: Coverage, opened: boolean }

function Conclusion({ company, coverage, opened }: PartProps) {
  const { data, compared, periodState: { period, selection } } = useToday(company, coverage)
  if (!data || !opened) return t('Hoy')
  return headline(data, compared.comparison, {
    period, preset: 'preset' in selection ? selection.preset : null, lastDay: coverage.last,
  })
}

function Reasons({ company, coverage, opened }: PartProps) {
  const { data, why, explain, scope, place, compared, periodState: { period } } = useToday(company, coverage)
  const parts = usePlaceParts(company, scope, place)
  // Un mes a medias no es el mes: se dice hasta qué día, y que el otro también se corta ahí (D135).
  const partial = data && isMonth(period, coverage.last) && period.to !== bucketEnd(period.from, 'month')
  const until = partial ? { day: dayAndMonth().format(new Date(`${period.to}T00:00:00Z`)) } : null
  const sentences = [
    ...(until ? [compared.comparison === 'year' && data?.previous
      ? t('Hasta el {day}, frente a los mismos días de {year}.', { ...until, year: data.previous.date_from.slice(0, 4) })
      : t('Hasta el {day}.', until)] : []),
    ...(parts.length > 0 ? [t('Solo {list}.', { list: parts.map(({ text }) => text).join(', ') })] : []),
    ...(explain && why.data ? movement(why.data) : []),
    ...(data?.comparison_unavailable_reason
      ? [`${asSentence(t('Sin comparación: {reason}', { reason: data.comparison_unavailable_reason }))}.`] : []),
  ]
  return opened && sentences.length > 0 && <p className="today-reasons">{sentences.join(' ')}</p>
}
