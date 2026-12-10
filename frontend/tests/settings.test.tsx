import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import { ProfilePage } from '../src/pages/ProfilePage'

const mocks = vi.hoisted(() => ({
  updateProfile: vi.fn(),
  changePassword: vi.fn(),
  logout: vi.fn(),
  deleteAccount: vi.fn(),
}))

vi.mock('../src/features/auth/useAuth', () => ({
  useAuth: () => ({
    user: {
      id: 8,
      email: 'student@example.com',
      first_name: 'Олена',
      last_name: 'Коваль',
      profile: {
        timezone: 'Europe/Kyiv',
        max_daily_minutes: 240,
        max_session_minutes: 90,
        default_priority_weight: '0.600',
        default_urgency_weight: '0.400',
      },
    },
    updateProfile: mocks.updateProfile,
    changePassword: mocks.changePassword,
    logout: mocks.logout,
    deleteAccount: mocks.deleteAccount,
  }),
}))

vi.mock('../src/features/availability/AvailabilityScheduleSettings', () => ({
  AvailabilityScheduleSettings: () => <div>Графік доступності</div>,
}))

describe('Settings page', () => {
  beforeEach(() => {
    mocks.updateProfile.mockResolvedValue(undefined)
    mocks.deleteAccount.mockResolvedValue(undefined)
  })

  afterEach(cleanup)

  it('зберігає особисті та стандартні параметри оптимізації', async () => {
    render(<MemoryRouter><ProfilePage /></MemoryRouter>)
    fireEvent.change(screen.getByLabelText(/Вага пріоритету/), { target: { value: '0.75' } })
    expect(screen.getByText('Терміновість: 25%')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Зберегти зміни' }))

    await waitFor(() => expect(mocks.updateProfile).toHaveBeenCalledWith(expect.objectContaining({
      first_name: 'Олена',
      default_priority_weight: 0.75,
      default_urgency_weight: 0.25,
    })))
  })

  it('підтверджує видалення акаунта паролем і явним текстом', async () => {
    render(<MemoryRouter><ProfilePage /></MemoryRouter>)
    fireEvent.click(screen.getByRole('button', { name: 'Видалити акаунт' }))
    fireEvent.change(screen.getAllByLabelText('Поточний пароль')[1], { target: { value: 'current-password' } })
    fireEvent.change(screen.getByLabelText('Для підтвердження введіть ВИДАЛИТИ'), { target: { value: 'ВИДАЛИТИ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Видалити назавжди' }))

    await waitFor(() => expect(mocks.deleteAccount).toHaveBeenCalledWith('current-password'))
  })
})
