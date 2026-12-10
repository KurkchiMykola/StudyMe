import { useQuery } from '@tanstack/react-query'
import { fetchActivityReport, type AnalyticsPeriod } from './analyticsApi'

export function useActivityReport(days: AnalyticsPeriod) {
  return useQuery({
    queryKey: ['analytics', 'activity', days],
    queryFn: () => fetchActivityReport(days),
  })
}
