import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  blockAdminUser,
  changeAdminUserRole,
  deleteAdminUser,
  fetchAdminAccess,
  fetchAdminAudit,
  fetchAdminDashboard,
  fetchAdminUser,
  fetchAdminUserActivity,
  fetchAdminUsers,
  unblockAdminUser,
  updateAdminUser,
  type AdminAuditFilters,
  type AdminUserFilters,
} from './adminApi'

export function useAdminAccess() {
  return useQuery({ queryKey: ['admin', 'access'], queryFn: fetchAdminAccess, staleTime: 60_000 })
}

export function useAdminDashboard(days: 7 | 30 | 90) {
  return useQuery({ queryKey: ['admin', 'dashboard', days], queryFn: () => fetchAdminDashboard(days) })
}

export function useAdminUsers(filters: AdminUserFilters) {
  return useQuery({ queryKey: ['admin', 'users', filters], queryFn: () => fetchAdminUsers(filters) })
}

export function useAdminUser(id: number) {
  return useQuery({ queryKey: ['admin', 'user', id], queryFn: () => fetchAdminUser(id), enabled: id > 0 })
}

export function useAdminUserActivity(id: number) {
  return useQuery({ queryKey: ['admin', 'user-activity', id], queryFn: () => fetchAdminUserActivity(id), enabled: id > 0 })
}

export function useAdminAudit(filters: AdminAuditFilters, enabled = true) {
  return useQuery({ queryKey: ['admin', 'audit', filters], queryFn: () => fetchAdminAudit(filters), enabled })
}

function useAdminAction<TInput, TOutput>(mutationFn: (input: TInput) => Promise<TOutput>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async (_data, input) => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ['admin', 'users'] }),
        client.invalidateQueries({ queryKey: ['admin', 'user'] }),
        client.invalidateQueries({ queryKey: ['admin', 'user-activity'] }),
        client.invalidateQueries({ queryKey: ['admin', 'dashboard'] }),
        client.invalidateQueries({ queryKey: ['admin', 'audit'] }),
      ])
      void input
    },
  })
}

export const useUpdateAdminUser = () => useAdminAction(updateAdminUser)
export const useBlockAdminUser = () => useAdminAction(blockAdminUser)
export const useUnblockAdminUser = () => useAdminAction(unblockAdminUser)
export const useDeleteAdminUser = () => useAdminAction(deleteAdminUser)
export const useChangeAdminUserRole = () => useAdminAction(changeAdminUserRole)
