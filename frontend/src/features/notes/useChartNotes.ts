/** Las notas de la empresa que tocan el periodo de un gráfico, ya agrupadas en sus columnas. */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useContext } from 'react'
import { useApi } from '../../api/context'
import type { Granularity, Period } from '../panel/period'
import { NotesCompany } from './context'
import { noteGroups } from './groups'

export function useChartNotes(starts: string[], granularity: Granularity, period: Period) {
  const api = useApi()
  const company = useContext(NotesCompany)
  const query = useQuery({
    queryKey: ['notes', company?.id, period.from, period.to],
    queryFn: () => api.listNotes(company!.id, period.from, period.to),
    enabled: company !== null,
    placeholderData: keepPreviousData,
  })
  const notes = company ? query.data ?? [] : []
  return { company, notes, groups: noteGroups(notes, starts, granularity), period, failed: query.isError }
}

export type ChartNotesData = ReturnType<typeof useChartNotes>
