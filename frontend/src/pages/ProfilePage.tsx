import { useState, type FormEvent } from 'react'
import { AlertTriangle, CheckCircle2, LoaderCircle, LockKeyhole, LogOut, Save, Trash2, UserRound } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { Modal } from '../components/ui/Modal'
import { getApiErrorMessage } from '../features/auth/authErrors'
import { useAuth } from '../features/auth/useAuth'
import { AvailabilityScheduleSettings } from '../features/availability/AvailabilityScheduleSettings'

export function ProfilePage() {
  const { user, updateProfile, changePassword, logout, deleteAccount } = useAuth()
  const navigate = useNavigate()
  const [profile, setProfile] = useState(() => ({
    first_name: user?.first_name ?? '',
    last_name: user?.last_name ?? '',
    timezone: user?.profile.timezone ?? 'Europe/Kyiv',
    max_daily_minutes: String(user?.profile.max_daily_minutes ?? 240),
    max_session_minutes: String(user?.profile.max_session_minutes ?? 90),
    default_priority_weight: Number(user?.profile.default_priority_weight ?? 0.6),
    default_urgency_weight: Number(user?.profile.default_urgency_weight ?? 0.4),
  }))
  const [profileError, setProfileError] = useState('')
  const [profileSaved, setProfileSaved] = useState(false)
  const [profileBusy, setProfileBusy] = useState(false)
  const [password, setPassword] = useState({ current_password: '', new_password: '', new_password_confirm: '' })
  const [passwordError, setPasswordError] = useState('')
  const [passwordBusy, setPasswordBusy] = useState(false)
  const [logoutBusy, setLogoutBusy] = useState(false)
  const [logoutError, setLogoutError] = useState('')
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deletePassword, setDeletePassword] = useState('')
  const [deleteConfirmation, setDeleteConfirmation] = useState('')
  const [deleteError, setDeleteError] = useState('')
  const [deleteBusy, setDeleteBusy] = useState(false)

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setProfileError('')
    setProfileSaved(false)
    setProfileBusy(true)
    try {
      await updateProfile({
        ...profile,
        max_daily_minutes: Number(profile.max_daily_minutes),
        max_session_minutes: Number(profile.max_session_minutes),
        default_priority_weight: profile.default_priority_weight,
        default_urgency_weight: profile.default_urgency_weight,
      })
      setProfileSaved(true)
    } catch (error) {
      setProfileError(getApiErrorMessage(error, 'Не вдалося зберегти зміни профілю.'))
    } finally {
      setProfileBusy(false)
    }
  }

  async function handleLogout() {
    setLogoutBusy(true)
    setLogoutError('')
    try {
      await logout()
    } catch {
      setLogoutError('Сесію завершено локально, але сервер не підтвердив вихід.')
    } finally {
      setLogoutBusy(false)
      navigate('/login', { replace: true })
    }
  }

  async function handleDeleteAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setDeleteError('')
    if (deleteConfirmation !== 'ВИДАЛИТИ') {
      setDeleteError('Введіть слово «ВИДАЛИТИ», щоб підтвердити дію.')
      return
    }
    setDeleteBusy(true)
    try {
      await deleteAccount(deletePassword)
      navigate('/', { replace: true })
    } catch (error) {
      setDeleteError(getApiErrorMessage(error, 'Не вдалося видалити акаунт.'))
    } finally {
      setDeleteBusy(false)
    }
  }

  async function savePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPasswordError('')
    if (password.new_password !== password.new_password_confirm) {
      setPasswordError('Нові паролі не збігаються.')
      return
    }
    setPasswordBusy(true)
    try {
      await changePassword(password)
      navigate('/login', { replace: true, state: { message: 'Пароль змінено. Увійдіть з новим паролем.' } })
    } catch (error) {
      setPasswordError(getApiErrorMessage(error, 'Не вдалося змінити пароль.'))
    } finally {
      setPasswordBusy(false)
    }
  }

  return (
    <section className="mx-auto max-w-4xl">
      <div className="mb-8">
        <p className="mb-2 text-sm font-semibold text-blue-700">Обліковий запис</p>
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">Налаштування</h1>
        <p className="mt-2 text-slate-500">Керуйте профілем, навчальними обмеженнями, розкладом і безпекою.</p>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.2fr_0.8fr]">
        <form onSubmit={saveProfile} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-7">
          <div className="mb-6 flex items-center gap-3">
            <span className="grid size-10 place-items-center rounded-xl bg-blue-50 text-blue-900"><UserRound size={19} /></span>
            <div><h2 className="font-semibold text-slate-900">Особисті дані</h2><p className="text-sm text-slate-500">{user?.email}</p></div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-sm font-medium text-slate-700">Ім’я<input value={profile.first_name} onChange={(event) => setProfile({ ...profile, first_name: event.target.value })} className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" /></label>
            <label className="text-sm font-medium text-slate-700">Прізвище<input value={profile.last_name} onChange={(event) => setProfile({ ...profile, last_name: event.target.value })} className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" /></label>
            <label className="text-sm font-medium text-slate-700 sm:col-span-2">Часовий пояс<input required value={profile.timezone} onChange={(event) => setProfile({ ...profile, timezone: event.target.value })} className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" placeholder="Europe/Kyiv" /></label>
            <label className="text-sm font-medium text-slate-700">Денне навантаження, хв<input type="number" min="1" max="1440" required value={profile.max_daily_minutes} onChange={(event) => setProfile({ ...profile, max_daily_minutes: event.target.value })} className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" /></label>
            <label className="text-sm font-medium text-slate-700">Максимум за сесію, хв<input type="number" min="1" max="1440" required value={profile.max_session_minutes} onChange={(event) => setProfile({ ...profile, max_session_minutes: event.target.value })} className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" /></label>
            <fieldset className="space-y-4 rounded-xl border border-slate-200 p-4 sm:col-span-2">
              <legend className="px-1 text-sm font-semibold text-slate-800">Стандартні параметри планування</legend>
              <label className="block text-sm font-medium text-slate-700">Вага пріоритету: {Math.round(profile.default_priority_weight * 100)}%
                <input type="range" min="0" max="1" step="0.05" value={profile.default_priority_weight} onChange={(event) => { const priority = Number(event.target.value); setProfile({ ...profile, default_priority_weight: priority, default_urgency_weight: 1 - priority }) }} className="mt-2 w-full accent-blue-900" />
              </label>
              <div className="flex items-center justify-between text-sm text-slate-600"><span>Терміновість: {Math.round(profile.default_urgency_weight * 100)}%</span><span>Сума ваг: 100%</span></div>
              <p className="text-xs leading-5 text-slate-500">Вища вага пріоритету сильніше враховує важливість завдання, а вага терміновості — близькість дедлайну. Налаштування автоматично застосуються під час наступної оптимізації.</p>
            </fieldset>
          </div>
          {profileError && <p role="alert" className="mt-4 rounded-xl bg-rose-50 px-3.5 py-3 text-sm text-rose-700">{profileError}</p>}
          {profileSaved && <p role="status" className="mt-4 inline-flex items-center gap-2 text-sm font-medium text-emerald-700"><CheckCircle2 size={17} /> Зміни профілю збережено.</p>}
          <button type="submit" disabled={profileBusy} className="mt-6 inline-flex items-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900 disabled:opacity-60">
            {profileBusy ? <LoaderCircle size={16} className="animate-spin" /> : <Save size={16} />}{profileBusy ? 'Зберігаємо…' : 'Зберегти зміни'}
          </button>
        </form>

        <form onSubmit={savePassword} className="h-fit rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-7">
          <div className="mb-6 flex items-center gap-3">
            <span className="grid size-10 place-items-center rounded-xl bg-indigo-50 text-indigo-900"><LockKeyhole size={19} /></span>
            <div><h2 className="font-semibold text-slate-900">Зміна пароля</h2><p className="text-sm text-slate-500">Після зміни потрібно увійти знову.</p></div>
          </div>
          <div className="space-y-4">
            <PasswordField label="Поточний пароль" value={password.current_password} onChange={(value) => setPassword({ ...password, current_password: value })} autoComplete="current-password" />
            <PasswordField label="Новий пароль" value={password.new_password} onChange={(value) => setPassword({ ...password, new_password: value })} autoComplete="new-password" />
            <PasswordField label="Підтвердження нового пароля" value={password.new_password_confirm} onChange={(value) => setPassword({ ...password, new_password_confirm: value })} autoComplete="new-password" />
          </div>
          {passwordError && <p role="alert" className="mt-4 rounded-xl bg-rose-50 px-3.5 py-3 text-sm text-rose-700">{passwordError}</p>}
          <button type="submit" disabled={passwordBusy} className="mt-6 inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60">
            {passwordBusy ? <LoaderCircle size={16} className="animate-spin" /> : <LockKeyhole size={16} />}{passwordBusy ? 'Оновлюємо…' : 'Змінити пароль'}
          </button>
        </form>
      </div>

      <AvailabilityScheduleSettings />

      <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-7">
        <div className="mb-5 flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-slate-100 text-slate-700"><LockKeyhole size={19} /></span>
          <div><h2 className="font-semibold text-slate-900">Безпека акаунта</h2><p className="text-sm text-slate-500">Керуйте входом і видаленням особистих даних.</p></div>
        </div>
        <div className="flex flex-wrap gap-3">
          <button type="button" disabled={logoutBusy} onClick={() => void handleLogout()} className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60">
            {logoutBusy ? <LoaderCircle size={16} className="animate-spin" /> : <LogOut size={16} />}{logoutBusy ? 'Виходимо…' : 'Вийти з акаунта'}
          </button>
          <button type="button" onClick={() => { setDeleteOpen(true); setDeleteError('') }} className="inline-flex items-center gap-2 rounded-xl border border-rose-200 px-4 py-2.5 text-sm font-semibold text-rose-700 hover:bg-rose-50">
            <Trash2 size={16} /> Видалити акаунт
          </button>
        </div>
        {logoutError && <p role="alert" className="mt-3 text-sm text-rose-700">{logoutError}</p>}
      </section>

      {deleteOpen && <Modal title="Видалити акаунт?" onClose={() => { if (!deleteBusy) setDeleteOpen(false) }} size="max-w-lg">
        <form onSubmit={handleDeleteAccount}>
          <div className="mb-5 flex gap-3 rounded-xl bg-rose-50 p-4 text-sm leading-6 text-rose-800"><AlertTriangle className="mt-0.5 shrink-0" size={18} /><p>Ця дія остаточно видалить акаунт, предмети, завдання, розклад та історію навчальних сесій. Відновити дані буде неможливо.</p></div>
          <label className="mb-4 block text-sm font-medium text-slate-700">Поточний пароль<input type="password" required autoComplete="current-password" value={deletePassword} onChange={(event) => setDeletePassword(event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 outline-none focus:border-rose-700 focus:ring-4 focus:ring-rose-900/10" /></label>
          <label className="block text-sm font-medium text-slate-700">Для підтвердження введіть ВИДАЛИТИ<input required value={deleteConfirmation} onChange={(event) => setDeleteConfirmation(event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 outline-none focus:border-rose-700 focus:ring-4 focus:ring-rose-900/10" /></label>
          {deleteError && <p role="alert" className="mt-4 rounded-xl bg-rose-50 px-3.5 py-3 text-sm text-rose-700">{deleteError}</p>}
          <div className="mt-6 flex justify-end gap-3"><button type="button" disabled={deleteBusy} onClick={() => setDeleteOpen(false)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700">Скасувати</button><button type="submit" disabled={deleteBusy} className="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-rose-800 disabled:opacity-60">{deleteBusy ? <LoaderCircle size={16} className="animate-spin" /> : <Trash2 size={16} />}{deleteBusy ? 'Видаляємо…' : 'Видалити назавжди'}</button></div>
        </form>
      </Modal>}
    </section>
  )
}

function PasswordField({ label, value, onChange, autoComplete }: { label: string; value: string; onChange: (value: string) => void; autoComplete: string }) {
  return <label className="block text-sm font-medium text-slate-700">{label}<input type="password" required minLength={8} autoComplete={autoComplete} value={value} onChange={(event) => onChange(event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" /></label>
}
