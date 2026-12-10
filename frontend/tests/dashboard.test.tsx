import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import type { DashboardSession, DashboardSummary } from '../src/features/dashboard/dashboardApi'
import { DashboardPage } from '../src/pages/DashboardPage'

const mocks = vi.hoisted(() => ({
  dashboardState: {} as Record<string, unknown>,
  subjectState: {} as Record<string, unknown>,
  completeMutation: vi.fn(),
  toast: vi.fn(),
}))

vi.mock('../src/features/auth/useAuth', () => ({
  useAuth: () => ({
    user: {
      id: 8,
      first_name: 'Олена',
      email: 'olena@example.com',
      profile: { timezone: 'Europe/Kyiv', max_daily_minutes: 240, max_session_minutes: 90 },
    },
  }),
}))

vi.mock('../src/features/dashboard/dashboardQueries', () => ({
  useDashboardSummary: () => mocks.dashboardState,
}))

vi.mock('../src/features/subjects/subjectQueries', () => ({
  useSubjects: () => mocks.subjectState,
  useSaveSubject: () => ({ mutateAsync: vi.fn(), isPending: false }),
}))

vi.mock('../src/features/tasks/taskQueries', () => ({
  useSaveTask: () => ({ mutateAsync: vi.fn(), isPending: false }),
}))

vi.mock('../src/features/calendar/calendarQueries', () => ({
  useCompleteStudySession: () => ({ mutateAsync: mocks.completeMutation, isPending: false }),
}))

vi.mock('../src/components/ui/useToast', () => ({
  useToast: () => mocks.toast,
}))

vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }: { children: unknown }) => <div>{children as never}</div>,
  PieChart: ({ children }: { children: unknown }) => <div data-testid="pie-chart">{children as never}</div>,
  Pie: () => null,
  Cell: () => null,
  Legend: () => null,
  Tooltip: () => null,
  BarChart: ({ children }: { children: unknown }) => <div data-testid="bar-chart">{children as never}</div>,
  Bar: () => null,
  CartesianGrid: () => null,
  XAxis: () => null,
  YAxis: () => null,
}))

function emptyDashboard(): DashboardSummary {
  return {
    timezone: 'Europe/Kyiv',
    today: '2026-12-10',
    week: { start_date: '2026-12-07', end_date: '2026-12-13' },
    task_stats: { total: 0, completed: 0, in_progress: 0, new: 0, overdue: 0, completion_percent: 0 },
    upcoming_deadlines: [],
    today_sessions: [],
    weekly_load: Array.from({ length: 7 }, (_, index) => ({
      date: `2026-12-${String(7 + index).padStart(2, '0')}`,
      planned_minutes: 0,
      session_count: 0,
    })),
    weekly_planned_minutes: 0,
  }
}

function renderDashboard(summary: DashboardSummary) {
  mocks.dashboardState = { data: summary, isPending: false, isError: false }
  mocks.subjectState = { data: { results: [{ id: 4, name: 'Фізика', color: '#3659A2' }] }, isLoading: false, isError: false }
  return render(<MemoryRouter><DashboardPage /></MemoryRouter>)
}

describe('Dashboard', () => {
  beforeEach(() => {
    mocks.completeMutation.mockResolvedValue({ id: 91, status: 'completed' })
    mocks.toast.mockReset()
  })

  afterEach(cleanup)

  it('показує початкові дії й не малює порожні графіки для нового користувача', () => {
    renderDashboard(emptyDashboard())

    expect(screen.getByText('Створити перший предмет')).toBeTruthy()
    expect(screen.getByText('Додати перше завдання')).toBeTruthy()
    expect(screen.queryByTestId('pie-chart')).toBeNull()
    expect(screen.queryByTestId('bar-chart')).toBeNull()
  })

  it('відображає активні завдання та терміновий прострочений дедлайн', () => {
    const data = emptyDashboard()
    data.task_stats = { total: 2, completed: 0, in_progress: 1, new: 1, overdue: 1, completion_percent: 0 }
    data.upcoming_deadlines = [{
      id: 22,
      title: 'Здати лабораторну',
      subject_id: 3,
      subject_name: 'Фізика',
      subject_color: '#3659A2',
      priority: 5,
      deadline: '2026-12-09T12:00:00+02:00',
      status: 'in_progress',
      is_overdue: true,
    }]
    renderDashboard(data)

    expect(screen.getByText('Здати лабораторну')).toBeTruthy()
    expect(screen.getAllByText('Прострочено').length).toBeGreaterThan(0)
    expect(screen.getAllByText('У процесі').length).toBeGreaterThan(0)
    expect(screen.getByTestId('pie-chart')).toBeTruthy()
  })

  it('показує частку виконаних завдань для користувача з історією', () => {
    const data = emptyDashboard()
    data.task_stats = { total: 3, completed: 3, in_progress: 0, new: 0, overdue: 0, completion_percent: 100 }
    renderDashboard(data)

    expect(screen.getAllByText('100%').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Виконано').length).toBeGreaterThan(0)
    expect(screen.getByTestId('pie-chart')).toBeTruthy()
  })

  it('показує сесію активного плану й зберігає фактичний час виконання', async () => {
    const data = emptyDashboard()
    data.task_stats = { total: 1, completed: 0, in_progress: 1, new: 0, overdue: 0, completion_percent: 0 }
    const start = new Date(Date.now() - 60 * 60_000).toISOString()
    const end = new Date(Date.now() - 30 * 60_000).toISOString()
    const session: DashboardSession = {
      id: 91,
      task_id: 7,
      task_title: 'Розбір задач',
      subject_name: 'Механіка',
      subject_color: '#3659A2',
      start_at: start,
      end_at: end,
      duration_minutes: 60,
      status: 'in_progress',
      source: 'optimizer',
      plan_id: 42,
    }
    data.today_sessions = [session]
    data.weekly_load[3] = { date: '2026-12-10', planned_minutes: 60, session_count: 1 }
    data.weekly_planned_minutes = 60
    renderDashboard(data)

    fireEvent.click(screen.getByRole('button', { name: 'Позначити виконаною: Розбір задач' }))
    const actualTime = screen.getByLabelText('Фактично витрачено, хвилин')
    fireEvent.change(actualTime, { target: { value: '45' } })
    fireEvent.click(screen.getByRole('button', { name: 'Позначити виконаною' }))

    await waitFor(() => expect(mocks.completeMutation).toHaveBeenCalledWith({ id: 91, minutes: 45 }))
    expect(mocks.toast).toHaveBeenCalledWith('Сесію позначено виконаною. Фактичний час збережено.')
  })
})
