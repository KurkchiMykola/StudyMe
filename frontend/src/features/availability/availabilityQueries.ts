import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createAvailabilityException,
  createAvailabilityRule,
  deleteAvailabilityException,
  deleteAvailabilityRule,
  fetchAvailabilityExceptions,
  fetchAvailabilityRules,
  fetchAvailableSlots,
  updateAvailabilityException,
  updateAvailabilityRule,
  type AvailabilityExceptionInput,
  type AvailabilityRuleInput,
} from './availabilityApi'

export const availabilityKeys = {
  all: ['availability'] as const,
  rules: ['availability', 'rules'] as const,
  exceptions: (startDate: string, endDate: string) => ['availability', 'exceptions', startDate, endDate] as const,
  slots: (startDate: string, endDate: string) => ['availability', 'slots', startDate, endDate] as const,
}

export function useAvailabilityRules() {
  return useQuery({
    queryKey: availabilityKeys.rules,
    queryFn: fetchAvailabilityRules,
    staleTime: 30_000,
  })
}

export function useAvailabilityExceptions(startDate: string, endDate: string) {
  return useQuery({
    queryKey: availabilityKeys.exceptions(startDate, endDate),
    queryFn: () => fetchAvailabilityExceptions(startDate, endDate),
    enabled: Boolean(startDate && endDate),
    staleTime: 30_000,
  })
}

export function useAvailableSlots(startDate: string, endDate: string) {
  return useQuery({
    queryKey: availabilityKeys.slots(startDate, endDate),
    queryFn: () => fetchAvailableSlots(startDate, endDate),
    enabled: Boolean(startDate && endDate),
    staleTime: 30_000,
  })
}

function useAvailabilityMutation<TInput, TResult>(mutationFn: (input: TInput) => Promise<TResult>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: availabilityKeys.all })
    },
  })
}

export function useSaveAvailabilityRule() {
  return useAvailabilityMutation(({ id, input }: { id?: number; input: AvailabilityRuleInput }) =>
    id ? updateAvailabilityRule(id, input) : createAvailabilityRule(input),
  )
}

export function useDeleteAvailabilityRule() {
  return useAvailabilityMutation((id: number) => deleteAvailabilityRule(id))
}

export function useSaveAvailabilityException() {
  return useAvailabilityMutation(({ id, input }: { id?: number; input: AvailabilityExceptionInput }) =>
    id ? updateAvailabilityException(id, input) : createAvailabilityException(input),
  )
}

export function useDeleteAvailabilityException() {
  return useAvailabilityMutation((id: number) => deleteAvailabilityException(id))
}
