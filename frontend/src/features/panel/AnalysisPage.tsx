/**
 * Lo común a las pantallas de análisis: el título y, cuando se sabe qué días tienen ventas, lo
 * demás. Sin ventas confirmadas, cómo conseguirlas.
 */

import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { NoSales } from './NoSales'

export function AnalysisPage({ company, title, back, part, description, waiting = false, before, noSales, children }: {
  company: Company, title: string, description?: string,
  /** El enlace para volver, encima del título. */
  back?: ReactNode,
  /** Lo que distingue una ficha de otra con la misma ruta. */
  part?: string,
  /** Falta algo más que las fechas: hasta tenerlo todo no se enseña nada, para que la página no salte. */
  waiting?: boolean
  /** Lo que no depende de que haya ventas. */
  before?: ReactNode, noSales?: ReactNode,
  children: (coverage: { first: string, last: string }) => ReactNode,
}) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })
  const { first_day: first, last_day: last } = coverage.data ?? {}
  const pending = coverage.isPending || waiting

  return (
    <>
      <PageHeader title={title} back={back} part={part}>{description && <p>{description}</p>}</PageHeader>
      {pending ? <Loading shape="page" /> : before}
      <ErrorMessage error={coverage.error} />
      {!pending && coverage.data && (first && last ? children({ first, last }) : noSales ?? <NoSales company={company} />)}
    </>
  )
}
