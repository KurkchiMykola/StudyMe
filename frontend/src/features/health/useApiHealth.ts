import { useQuery } from '@tanstack/react-query'
import { apiClient } from '../../api/client'
import type { ApiHealth } from '../../types/api'

async function fetchApiHealth(): Promise<ApiHealth> {
  const { data } = await apiClient.get<ApiHealth>('/health/')
  return data
}

export function useApiHealth() {
  return useQuery({
    queryKey: ['api-health'],
    queryFn: fetchApiHealth,
    staleTime: 15_000,
  })
}
