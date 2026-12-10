import { apiClient } from '../../api/client'

export interface AvailabilityRule {
  id: number
  weekday: number
  start_time: string
  end_time: string
  is_active: boolean
}

export type AvailabilityExceptionType = 'replace' | 'add' | 'block'

export interface AvailabilityException {
  id: number
  date: string
  start_time: string
  end_time: string
  type: AvailabilityExceptionType
  description: string
  is_all_day: boolean
}

export interface AvailabilityRuleInput {
  weekday: number
  start_time: string
  end_time: string
  is_active: boolean
}

export interface AvailabilityExceptionInput {
  date: string
  start_time: string
  end_time: string
  type: AvailabilityExceptionType
  description: string
  is_all_day: boolean
}

interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface AvailableInterval {
  start_at: string
  end_at: string
  duration_minutes: number
}

export interface AvailableSlotsResponse {
  timezone: string
  start_date: string
  end_date: string
  total_minutes: number
  intervals: AvailableInterval[]
}

async function fetchAll<T>(path: string, params: Record<string, string | number>) {
  const items: T[] = []
  let page = 1
  let count = 0
  do {
    const { data } = await apiClient.get<PaginatedResponse<T>>(path, { params: { ...params, page, page_size: 100 } })
    items.push(...data.results)
    count = data.count
    page += 1
  } while (items.length < count)
  return items
}

export function fetchAvailabilityRules() {
  return fetchAll<AvailabilityRule>('/v1/availability/rules/', {})
}

export function fetchAvailabilityExceptions(startDate: string, endDate: string) {
  return fetchAll<AvailabilityException>('/v1/availability/exceptions/', { start_date: startDate, end_date: endDate })
}

export async function createAvailabilityRule(input: AvailabilityRuleInput) {
  const { data } = await apiClient.post<AvailabilityRule>('/v1/availability/rules/', input)
  return data
}

export async function updateAvailabilityRule(id: number, input: AvailabilityRuleInput) {
  const { data } = await apiClient.patch<AvailabilityRule>(`/v1/availability/rules/${id}/`, input)
  return data
}

export async function deleteAvailabilityRule(id: number) {
  await apiClient.delete(`/v1/availability/rules/${id}/`)
}

export async function createAvailabilityException(input: AvailabilityExceptionInput) {
  const { data } = await apiClient.post<AvailabilityException>('/v1/availability/exceptions/', input)
  return data
}

export async function updateAvailabilityException(id: number, input: AvailabilityExceptionInput) {
  const { data } = await apiClient.patch<AvailabilityException>(`/v1/availability/exceptions/${id}/`, input)
  return data
}

export async function deleteAvailabilityException(id: number) {
  await apiClient.delete(`/v1/availability/exceptions/${id}/`)
}

export async function fetchAvailableSlots(startDate: string, endDate: string) {
  const { data } = await apiClient.get<AvailableSlotsResponse>('/v1/availability/slots/', {
    params: { start_date: startDate, end_date: endDate },
  })
  return data
}
