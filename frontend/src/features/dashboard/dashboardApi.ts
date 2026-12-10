import { apiClient } from '../../api/client'

export type DashboardTaskStatus = 'new' | 'in_progress' | 'completed' | 'archived'
export type DashboardSessionStatus = 'planned' | 'in_progress' | 'completed'

export interface DashboardTaskStats {
  total: number
  completed: number
  in_progress: number
  new: number
  overdue: number
  completion_percent: number
}

export interface DashboardDeadline {
  id: number
  title: string
  subject_id: number
  subject_name: string
  subject_color: string
  priority: number
  deadline: string
  status: DashboardTaskStatus
  is_overdue: boolean
}

export interface DashboardSession {
  id: number
  task_id: number
  task_title: string
  subject_name: string
  subject_color: string
  start_at: string
  end_at: string
  duration_minutes: number
  status: DashboardSessionStatus
  source: 'manual' | 'optimizer'
  plan_id: number | null
}

export interface DashboardDailyLoad {
  date: string
  planned_minutes: number
  session_count: number
}

export interface DashboardSummary {
  timezone: string
  today: string
  week: { start_date: string; end_date: string }
  task_stats: DashboardTaskStats
  upcoming_deadlines: DashboardDeadline[]
  today_sessions: DashboardSession[]
  weekly_load: DashboardDailyLoad[]
  weekly_planned_minutes: number
}

export async function fetchDashboardSummary() {
  const { data } = await apiClient.get<DashboardSummary>('/v1/analytics/dashboard/')
  return data
}
