import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'

const mocks = vi.hoisted(() => ({
  useAdminAccess: vi.fn(),
  useAdminUsers: vi.fn(),
  useAdminDashboard: vi.fn(),
  useAdminAudit: vi.fn(),
  useAdminUser: vi.fn(),
  useAdminUserActivity: vi.fn(),
  block: vi.fn(),
  unblock: vi.fn(),
  remove: vi.fn(),
  update: vi.fn(),
  role: vi.fn(),
}))

vi.mock('../src/features/admin/adminQueries', () => ({
  useAdminAccess: mocks.useAdminAccess,
  useAdminUsers: mocks.useAdminUsers,
  useAdminDashboard: mocks.useAdminDashboard,
  useAdminAudit: mocks.useAdminAudit,
  useAdminUser: mocks.useAdminUser,
  useAdminUserActivity: mocks.useAdminUserActivity,
  useBlockAdminUser: () => ({ mutateAsync: mocks.block, isPending: false }),
  useUnblockAdminUser: () => ({ mutateAsync: mocks.unblock, isPending: false }),
  useDeleteAdminUser: () => ({ mutateAsync: mocks.remove, isPending: false }),
  useUpdateAdminUser: () => ({ mutateAsync: mocks.update, isPending: false }),
  useChangeAdminUserRole: () => ({ mutateAsync: mocks.role, isPending: false }),
}))

vi.mock('../src/features/admin/adminAccessContext', () => ({ useAdminAccessContext: () => adminAccess }))
vi.mock('../src/components/ui/useToast', () => ({ useToast: () => vi.fn() }))
vi.mock('../src/features/auth/useAuth', () => ({ useAuth: () => ({ user: { is_staff: false }, status: 'authenticated' }) }))

import { AdminRoute } from '../src/features/admin/AdminRoute'
import { AdminAuditLogPage } from '../src/pages/admin/AdminAuditLogPage'
import { AdminUsersPage } from '../src/pages/admin/AdminUsersPage'
import { Sidebar } from '../src/components/layout/Sidebar'
import type { AdminAccess, AdminUser } from '../src/features/admin/adminApi'

const adminAccess: AdminAccess = {
  id: 99,
  email: 'root@example.test',
  first_name: 'Root',
  last_name: '',
  role: 'superuser',
  permissions: ['view_admin_dashboard', 'view_users', 'manage_users', 'block_users', 'delete_users', 'view_audit_logs', 'manage_admin_roles'],
}

const target: AdminUser = {
  id: 1,
  email: 'target@example.test',
  first_name: 'Анна',
  last_name: 'Коваль',
  date_joined: '2026-12-01T10:00:00Z',
  last_login: null,
  is_active: true,
  role: 'user',
}

function renderUsersPage() {
  return render(<MemoryRouter><AdminUsersPage /></MemoryRouter>)
}

describe('StudyMe Admin Panel', () => {
  afterEach(() => cleanup())

  beforeEach(() => {
    vi.clearAllMocks()
    mocks.useAdminUsers.mockReturnValue({ isPending: false, isError: false, data: { count: 1, next: null, previous: null, results: [target] }, refetch: vi.fn() })
    mocks.useAdminAudit.mockReturnValue({ isPending: false, isError: false, data: { count: 0, next: null, previous: null, results: [] }, refetch: vi.fn() })
    mocks.block.mockResolvedValue(target)
    mocks.remove.mockResolvedValue(undefined)
  })

  it('shows a 403 state when the backend denies administrative access', () => {
    mocks.useAdminAccess.mockReturnValue({
      isPending: false,
      isError: true,
      error: Object.assign(new Error('Forbidden'), { isAxiosError: true, response: { status: 403 } }),
      refetch: vi.fn(),
    })
    render(<MemoryRouter><AdminRoute /></MemoryRouter>)
    expect(screen.getByRole('heading', { name: 'Доступ заборонено' })).toBeTruthy()
  })

  it('renders the server user table and submits the debounced search filter', async () => {
    renderUsersPage()
    expect(screen.getByText('target@example.test')).toBeTruthy()
    const search = screen.getByRole('textbox', { name: 'Пошук користувачів' })
    fireEvent.change(search, { target: { value: ' target@example.test ' } })
    await waitFor(() => {
      expect(mocks.useAdminUsers).toHaveBeenLastCalledWith(expect.objectContaining({ search: 'target@example.test' }))
    }, { timeout: 1200 })
    expect(screen.getByText('Пошук користувачів').className).not.toContain('sr-only')
  })

  it('requires a reason before submitting a block confirmation', async () => {
    renderUsersPage()
    fireEvent.click(screen.getByRole('button', { name: 'Заблокувати target@example.test' }))
    const reason = screen.getByLabelText('Причина блокування') as HTMLInputElement
    expect(reason.required).toBe(true)
    fireEvent.change(reason, { target: { value: 'Порушення правил сервісу' } })
    fireEvent.click(screen.getByRole('button', { name: 'Заблокувати' }))
    await waitFor(() => expect(mocks.block).toHaveBeenCalledWith({ id: 1, reason: 'Порушення правил сервісу' }))
  })

  it('requires the target email before submitting permanent deletion', async () => {
    renderUsersPage()
    fireEvent.click(screen.getByRole('button', { name: 'Видалити target@example.test' }))
    const email = screen.getByLabelText('Введіть email: target@example.test') as HTMLInputElement
    const reason = screen.getByLabelText('Причина видалення') as HTMLInputElement
    expect(email.required).toBe(true)
    expect(reason.required).toBe(true)
    fireEvent.change(email, { target: { value: target.email } })
    fireEvent.change(reason, { target: { value: 'Підтверджений запит' } })
    fireEvent.click(screen.getByRole('button', { name: 'Видалити назавжди' }))
    await waitFor(() => expect(mocks.remove).toHaveBeenCalledWith({ id: 1, confirmation_email: target.email, reason: 'Підтверджений запит' }))
  })

  it('does not show the admin navigation item to a regular user', () => {
    render(<MemoryRouter><Sidebar open onNavigate={() => undefined} /></MemoryRouter>)
    expect(screen.queryByText('Адмінпанель')).toBeNull()
  })

  it('aligns the audit filters with a label for each control', () => {
    render(<MemoryRouter><AdminAuditLogPage /></MemoryRouter>)
    expect(screen.getByRole('textbox', { name: 'Пошук за email цільового користувача' })).toBeTruthy()
    expect(screen.getByLabelText('Від')).toBeTruthy()
    expect(screen.getByLabelText('До')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Очистити фільтри' })).toBeTruthy()
  })
})
