import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  changeTaskStatus,
  completeTask,
  createTask,
  deleteTask,
  fetchTask,
  fetchTasks,
  updateTask,
  type TaskFilters,
  type TaskInput,
  type TaskStatus,
} from './taskApi'

export const taskKeys = {
  all: ['tasks'] as const,
  list: (filters: TaskFilters) => ['tasks', 'list', filters] as const,
  detail: (id: number) => ['tasks', 'detail', id] as const,
}

export function useTasks(filters: TaskFilters = {}) {
  return useQuery({
    queryKey: taskKeys.list(filters),
    queryFn: () => fetchTasks(filters),
    staleTime: 15_000,
  })
}

export function useTask(id: number) {
  return useQuery({
    queryKey: taskKeys.detail(id),
    queryFn: () => fetchTask(id),
    enabled: Number.isInteger(id) && id > 0,
  })
}

function useTaskMutation<TInput, TResult>(mutationFn: (input: TInput) => Promise<TResult>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: taskKeys.all }),
        queryClient.invalidateQueries({ queryKey: ['subjects'] }),
        queryClient.invalidateQueries({ queryKey: ['analytics', 'dashboard'] }),
      ])
    },
  })
}

export function useSaveTask() {
  return useTaskMutation(({ id, input }: { id?: number; input: TaskInput }) => id ? updateTask(id, input) : createTask(input))
}

export function useDeleteTask() {
  return useTaskMutation((id: number) => deleteTask(id))
}

export function useChangeTaskStatus() {
  return useTaskMutation(({ id, status }: { id: number; status: TaskStatus }) => changeTaskStatus(id, status))
}

export function useCompleteTask() {
  return useTaskMutation((id: number) => completeTask(id))
}
