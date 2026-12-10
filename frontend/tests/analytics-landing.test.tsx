import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import type { ActivityReport } from '../src/features/analytics/analyticsApi'
import { AnalyticsPage } from '../src/pages/AnalyticsPage'
import { LandingPage } from '../src/pages/LandingPage'

const mocks = vi.hoisted(() => ({ query: {} as Record<string, unknown>, user: null as { first_name: string } | null }))

vi.mock('@tanstack/react-query', () => ({ useQuery: () => mocks.query }))
vi.mock('../src/features/auth/useAuth', () => ({ useAuth: () => ({ user: mocks.user }) }))
vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }: { children: unknown }) => <div>{children as never}</div>,
  Bar: () => null,
  BarChart: ({ children }: { children: unknown }) => <div>{children as never}</div>,
  CartesianGrid: () => null,
  ComposedChart: ({ children }: { children: unknown }) => <div>{children as never}</div>,
  Legend: () => null,
  Line: () => null,
  LineChart: ({ children }: { children: unknown }) => <div>{children as never}</div>,
  Tooltip: () => null,
  XAxis: () => null,
  YAxis: () => null,
}))

const emptyReport: ActivityReport = {
  timezone: 'Europe/Kyiv',
  period_days: 30,
  start_date: '2026-11-11',
  end_date: '2026-12-10',
  task_stats: { total: 0, completed: 0, active: 0, overdue: 0, completion_percent: 0 },
  daily_activity: [],
  weekly_activity: [],
  subject_distribution: [],
  planning_efficiency: { planned_minutes: 0, actual_minutes: 0, difference_minutes: 0, completed_planned_sessions: 0 },
}

describe('Analytics and public landing', () => {
  afterEach(() => { cleanup(); mocks.user = null })

  it('показує empty state, якщо користувач ще не має сесій', () => {
    mocks.query = { data: emptyReport, isPending: false, isError: false }
    render(<MemoryRouter><AnalyticsPage /></MemoryRouter>)
    expect(screen.getByText('Поки недостатньо даних')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Створити навчальний план' }).getAttribute('href')).toBe('/optimization')
  })

  it('має перемикачі аналітичного періоду', () => {
    mocks.query = { data: emptyReport, isPending: false, isError: false }
    render(<MemoryRouter><AnalyticsPage /></MemoryRouter>)
    fireEvent.click(screen.getByRole('button', { name: '90 днів' }))
    expect(screen.getByRole('button', { name: '90 днів' }).getAttribute('aria-pressed')).toBe('true')
  })

  it('показує публічну головну та посилання на реєстрацію й вхід', () => {
    render(<MemoryRouter><LandingPage /></MemoryRouter>)
    expect(screen.getByRole('heading', { name: 'Навчайся продуктивніше. Плануй розумніше' })).toBeTruthy()
    expect(screen.getAllByRole('link', { name: 'Почати планування' }).every((link) => link.getAttribute('href') === '/register')).toBe(true)
    expect(screen.getAllByRole('link', { name: 'Увійти' })[0].getAttribute('href')).toBe('/login')
  })
})
