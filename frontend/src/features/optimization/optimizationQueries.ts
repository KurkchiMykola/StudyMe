import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { availabilityKeys } from '../availability/availabilityQueries'
import { calendarKeys } from '../calendar/calendarQueries'
import { deleteDraftPlan, fetchOptimizationTasks, fetchPlan, fetchPlans, optimizePlan, activatePlan, type OptimizePlanInput } from './optimizationApi'

export const optimizationKeys = {
  all: ['optimization'] as const,
  tasks: ['optimization', 'tasks'] as const,
  plans: ['optimization', 'plans'] as const,
  detail: (id: number) => ['optimization', 'plan', id] as const,
}

export function useOptimizationTasks() {
  return useQuery({ queryKey: optimizationKeys.tasks, queryFn: fetchOptimizationTasks, staleTime: 15_000 })
}

export function usePlanHistory() {
  return useQuery({ queryKey: optimizationKeys.plans, queryFn: fetchPlans, staleTime: 15_000 })
}

export function usePlan(id: number | null) {
  return useQuery({
    queryKey: optimizationKeys.detail(id ?? 0),
    queryFn: () => fetchPlan(id!),
    enabled: id !== null,
  })
}

function usePlanMutation<TInput, TResult>(mutationFn: (input: TInput) => Promise<TResult>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: optimizationKeys.plans }),
        queryClient.invalidateQueries({ queryKey: optimizationKeys.all }),
        queryClient.invalidateQueries({ queryKey: availabilityKeys.all }),
        queryClient.invalidateQueries({ queryKey: calendarKeys.all }),
      ])
    },
  })
}

export function useOptimizePlan() {
  return usePlanMutation((input: OptimizePlanInput) => optimizePlan(input))
}

export function useActivatePlan() {
  return usePlanMutation((id: number) => activatePlan(id))
}

export function useDeleteDraftPlan() {
  return usePlanMutation((id: number) => deleteDraftPlan(id))
}
