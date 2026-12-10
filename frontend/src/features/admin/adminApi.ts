import { apiClient } from '../../api/client'

export type AdminPermission =
  | 'view_admin_dashboard'
  | 'view_users'
  | 'manage_users'
  | 'block_users'
  | 'delete_users'
  | 'view_audit_logs'
  | 'manage_admin_roles'

export type AdminRole = 'user' | 'admin' | 'superuser'
export type AdminAction = 'USER_CREATED' | 'USER_BLOCKED' | 'USER_UNBLOCKED' | 'USER_UPDATED' | 'USER_DELETED' | 'USER_ROLE_CHANGED'

export interface AdminAccess {
  id: number
  email: string
  first_name: string
  last_name: string
  role: AdminRole
  permissions: AdminPermission[]
}

export interface AdminUser {
  id: number
  email: string
  first_name: string
  last_name: string
  date_joined: string
  last_login: string | null
  is_active: boolean
  role: AdminRole
  is_staff?: boolean
  is_superuser?: boolean
  permissions?: AdminPermission[]
}

export interface AdminPage<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface AdminUserFilters {
  page: number
  page_size: number
  search?: string
  status?: 'all' | 'active' | 'blocked'
  role?: 'all' | AdminRole
  date_from?: string
  date_to?: string
  ordering?: string
}

export interface AdminAuditFilters {
  page: number
  page_size: number
  action?: AdminAction | ''
  actor_id?: string
  target_user_id?: number
  search?: string
  date_from?: string
  date_to?: string
}

export interface AdminAuditEntry {
  id: number
  actor_snapshot_id: number | null
  actor_email_snapshot: string
  actor_name: string
  target_user_id: number
  target_email: string
  action: AdminAction
  reason: string
  details: Record<string, unknown>
  created_at: string
}

export interface AdminDashboard {
  period_days: 7 | 30 | 90
  start_date: string
  end_date: string
  stats: {
    total: number
    active: number
    blocked: number
    administrators: number
    new_registrations_7_days: number
    subjects: number
    tasks: number
    plans: number
  }
  account_status: { active: number; blocked: number }
  registrations: { date: string; registrations: number; cumulative_users: number }[]
  plan_usage: { date: string; created_plans: number; activated_plans: number }[]
  plan_statuses: { status: string; count: number }[]
  recent_actions: Omit<AdminAuditEntry, 'details'>[]
}

export interface AdminUserActivity {
  subject_count: number
  task_count: number
  completed_task_count: number
  plan_count: number
  session_count: number
  actual_study_minutes: number
}

export async function fetchAdminAccess() {
  const { data } = await apiClient.get<AdminAccess>('/admin/access/')
  return data
}

export async function fetchAdminDashboard(days: 7 | 30 | 90) {
  const { data } = await apiClient.get<AdminDashboard>('/admin/dashboard/', { params: { days } })
  return data
}

export async function fetchAdminUsers(filters: AdminUserFilters) {
  const { data } = await apiClient.get<AdminPage<AdminUser>>('/admin/users/', { params: filters })
  return data
}

export async function fetchAdminUser(id: number) {
  const { data } = await apiClient.get<AdminUser>(`/admin/users/${id}/`)
  return data
}

export async function fetchAdminUserActivity(id: number) {
  const { data } = await apiClient.get<AdminUserActivity>(`/admin/users/${id}/activity/`)
  return data
}

export async function updateAdminUser(input: { id: number; email: string; first_name: string; last_name: string; reason?: string }) {
  const { id, ...body } = input
  const { data } = await apiClient.patch<AdminUser>(`/admin/users/${id}/`, body)
  return data
}

export async function blockAdminUser(input: { id: number; reason: string }) {
  const { id, reason } = input
  const { data } = await apiClient.post<AdminUser>(`/admin/users/${id}/block/`, { reason })
  return data
}

export async function unblockAdminUser(input: { id: number; reason?: string }) {
  const { id, reason = '' } = input
  const { data } = await apiClient.post<AdminUser>(`/admin/users/${id}/unblock/`, { reason })
  return data
}

export async function deleteAdminUser(input: { id: number; confirmation_email: string; reason: string }) {
  const { id, ...body } = input
  await apiClient.delete(`/admin/users/${id}/`, { data: body })
}

export async function changeAdminUserRole(input: { id: number; role: AdminRole; permissions: AdminPermission[]; reason: string }) {
  const { id, ...body } = input
  const { data } = await apiClient.post<AdminUser>(`/admin/users/${id}/role/`, body)
  return data
}

export async function fetchAdminAudit(filters: AdminAuditFilters) {
  const { data } = await apiClient.get<AdminPage<AdminAuditEntry>>('/admin/audit-log/', { params: filters })
  return data
}
