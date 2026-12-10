import { apiClient } from '../../api/client'

export interface Subject {
  id: number
  name: string
  teacher: string
  description: string
  color: string
  created_at: string
  updated_at: string
  task_count: number
  active_task_count: number
  completed_task_count: number
  progress_percent: number
}

export interface SubjectInput {
  name: string
  teacher: string
  description: string
  color: string
}

export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface SubjectFilters {
  search?: string
  ordering?: string
  page?: number
  page_size?: number
}

export async function fetchSubjects(filters: SubjectFilters = {}) {
  const { data } = await apiClient.get<PaginatedResponse<Subject>>('/v1/subjects/', { params: filters })
  return data
}

export async function fetchSubject(id: number) {
  const { data } = await apiClient.get<Subject>(`/v1/subjects/${id}/`)
  return data
}

export async function createSubject(input: SubjectInput) {
  const { data } = await apiClient.post<Subject>('/v1/subjects/', input)
  return data
}

export async function updateSubject(id: number, input: SubjectInput) {
  const { data } = await apiClient.patch<Subject>(`/v1/subjects/${id}/`, input)
  return data
}

export async function deleteSubject(id: number) {
  await apiClient.delete(`/v1/subjects/${id}/`)
}
