import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  cancelStudySession,
  completeStudySession,
  createStudySession,
  fetchCalendarEvents,
  fetchCalendarTasks,
  updateStudySession,
  type StudySessionInput,
} from './calendarApi'

export const calendarKeys = {
  all: ['calendarEvents'] as const,
  range: (userId: number, start: string, end: string) => ['calendarEvents', userId, start, end] as const,
}

export function useCalendarEvents(userId: number, start: string, end: string) {
  return useQuery({
    queryKey: calendarKeys.range(userId, start, end),
    queryFn: () => fetchCalendarEvents(start, end),
    enabled: Boolean(userId && start && end),
    staleTime: 15_000,
  })
}

export function useCalendarTasks(userId: number) {
  return useQuery({
    queryKey: ['calendarTasks', userId],
    queryFn: fetchCalendarTasks,
    enabled: Boolean(userId),
    staleTime: 30_000,
  })
}

function useCalendarMutation<TInput, TResult>(mutationFn: (input: TInput) => Promise<TResult>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: calendarKeys.all }),
        queryClient.invalidateQueries({ queryKey: ['sessions'] }),
        queryClient.invalidateQueries({ queryKey: ['tasks'] }),
        queryClient.invalidateQueries({ queryKey: ['analytics'] }),
      ])
    },
  })
}

export function useCreateStudySession() {
  return useCalendarMutation((input: StudySessionInput) => createStudySession(input))
}

export function useUpdateStudySession() {
  return useCalendarMutation(({ id, input }: { id: number; input: Partial<StudySessionInput> }) => updateStudySession(id, input))
}

export function useCompleteStudySession() {
  return useCalendarMutation(({ id, minutes }: { id: number; minutes: number }) => completeStudySession(id, minutes))
}

export function useCancelStudySession() {
  return useCalendarMutation((id: number) => cancelStudySession(id))
}
