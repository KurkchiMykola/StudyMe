import { useQuery } from '@tanstack/react-query'
import { fetchDashboardSummary } from './dashboardApi'

export const dashboardKeys = {
  all: ['analytics', 'dashboard'] as const,
}

export function useDashboardSummary() {
  return useQuery({
    queryKey: dashboardKeys.all,
    queryFn: fetchDashboardSummary,
    staleTime: 15_000,
    refetchOnWindowFocus: true,
  })
}
