import { apiClient } from '../../api/client'
import type { Task } from '../tasks/taskApi'
import type { PaginatedResponse } from '../subjects/subjectApi'

export interface OptimizationSettings {
  alpha: number
  beta: number
  time_limit_seconds: number
  max_daily_minutes: number
  max_session_minutes: number
}

export interface PlannedTask {
  task_id: number | string
  title: string
  required_minutes: number
  planned_minutes: number
  remaining_minutes: number
  weight: number
  status: 'scheduled' | 'partially_scheduled' | 'unscheduled' | string
  diagnostic_codes: string[]
}

export interface PlanDiagnostic {
  code: string
  message: string
  task_id?: number | string | null
  severity: 'info' | 'warning' | 'error' | string
  details?: Record<string, string | number | boolean> | null
}

export interface DailyLoad {
  date: string
  planned_minutes: number
  fixed_minutes: number
  total_minutes: number
  max_daily_minutes: number
}

export interface PlanSession {
  id: number
  task_id: number
  task_title: string
  plan_id: number | null
  start_at: string
  end_at: string
  duration_minutes: number
  actual_duration_minutes: number | null
  status: string
  source: string
  notes: string
}

export interface CalculationSummary {
  solver_status: 'optimal' | 'feasible' | 'infeasible' | 'not_solved' | string
  solver_message: string
  scheduled_tasks: PlannedTask[]
  partially_scheduled_tasks: PlannedTask[]
  unscheduled_tasks: PlannedTask[]
  total_planned_minutes: number
  daily_load: DailyLoad[]
  diagnostics: PlanDiagnostic[]
}

export interface StudyPlan {
  id: number
  start_date: string
  end_date: string
  status: 'draft' | 'active' | 'completed' | 'archived' | string
  optimizer_status: 'not_run' | 'queued' | 'running' | 'succeeded' | 'infeasible' | 'failed' | string
  objective_value: string | null
  planned_minutes: number
  session_count: number
  scheduled_task_count: number
  created_at: string
  activated_at: string | null
  optimization_settings: OptimizationSettings
  calculation_summary: CalculationSummary
  sessions: PlanSession[]
}

export interface OptimizePlanInput {
  start_date: string
  end_date: string
  optimization_settings: OptimizationSettings
}

export async function fetchOptimizationTasks() {
  const tasks: Task[] = []
  let page = 1
  let count = 0
  do {
    const { data } = await apiClient.get<PaginatedResponse<Task>>('/v1/tasks/', {
      params: { page, page_size: 100 },
    })
    tasks.push(...data.results)
    count = data.count
    page += 1
  } while (tasks.length < count)
  return tasks
}

export async function fetchPlans() {
  const { data } = await apiClient.get<PaginatedResponse<StudyPlan>>('/v1/plans/', {
    params: { page: 1, page_size: 50 },
  })
  return data
}

export async function fetchPlan(id: number) {
  const { data } = await apiClient.get<StudyPlan>(`/v1/plans/${id}/`)
  return data
}

export async function optimizePlan(input: OptimizePlanInput) {
  const { data } = await apiClient.post<StudyPlan>('/v1/plans/optimize/', input)
  return data
}

export async function activatePlan(id: number) {
  const { data } = await apiClient.post<StudyPlan>(`/v1/plans/${id}/activate/`)
  return data
}

export async function deleteDraftPlan(id: number) {
  await apiClient.delete(`/v1/plans/${id}/`)
}
