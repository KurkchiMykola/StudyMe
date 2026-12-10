import { apiClient } from '../../api/client'

export type AnalyticsPeriod = 7 | 30 | 90

export interface TaskAnalytics {
  total: number
  completed: number
  active: number
  overdue: number
  completion_percent: number
}

export interface ActivityDay {
  date: string
  planned_minutes: number
  actual_minutes: number
  completed_sessions: number
}

export interface ActivityWeek {
  week_start: string
  planned_minutes: number
  actual_minutes: number
  completed_sessions: number
}

export interface SubjectActivity {
  subject_id: number
  subject_name: string
  color: string
  planned_minutes: number
  actual_minutes: number
  planned_share_percent: number
  actual_share_percent: number
}

export interface ActivityReport {
  timezone: string
  period_days: AnalyticsPeriod
  start_date: string
  end_date: string
  task_stats: TaskAnalytics
  daily_activity: ActivityDay[]
  weekly_activity: ActivityWeek[]
  subject_distribution: SubjectActivity[]
  planning_efficiency: {
    planned_minutes: number
    actual_minutes: number
    difference_minutes: number
    completed_planned_sessions: number
  }
}

export async function fetchActivityReport(days: AnalyticsPeriod) {
  const { data } = await apiClient.get<ActivityReport>('/v1/analytics/activity/', { params: { days } })
  return data
}
