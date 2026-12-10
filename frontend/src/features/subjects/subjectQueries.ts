import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createSubject,
  deleteSubject,
  fetchSubject,
  fetchSubjects,
  updateSubject,
  type SubjectFilters,
  type SubjectInput,
} from './subjectApi'

export const subjectKeys = {
  all: ['subjects'] as const,
  list: (filters: SubjectFilters) => ['subjects', 'list', filters] as const,
  detail: (id: number) => ['subjects', 'detail', id] as const,
}

export function useSubjects(filters: SubjectFilters = {}) {
  return useQuery({
    queryKey: subjectKeys.list(filters),
    queryFn: () => fetchSubjects(filters),
    staleTime: 30_000,
  })
}

export function useSubject(id: number) {
  return useQuery({
    queryKey: subjectKeys.detail(id),
    queryFn: () => fetchSubject(id),
    enabled: Number.isInteger(id) && id > 0,
  })
}

export function useSaveSubject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, input }: { id?: number; input: SubjectInput }) => id ? updateSubject(id, input) : createSubject(input),
    onSuccess: async (subject) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: subjectKeys.all }),
        queryClient.invalidateQueries({ queryKey: ['tasks'] }),
      ])
      queryClient.setQueryData(subjectKeys.detail(subject.id), subject)
    },
  })
}

export function useDeleteSubject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteSubject,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: subjectKeys.all }),
        queryClient.invalidateQueries({ queryKey: ['tasks'] }),
      ])
    },
  })
}
