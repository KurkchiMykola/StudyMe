import { useState, type FormEvent } from 'react'
import { ArrowRight, LoaderCircle } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { getApiErrorMessage } from './authErrors'
import { AuthFrame } from './AuthFrame'
import { useAuth } from './useAuth'

export function RegisterPage() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ first_name: '', last_name: '', email: '', password: '', password_confirm: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function setField(field: keyof typeof form, value: string) {
    setForm((previous) => ({ ...previous, [field]: value }))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    if (form.password !== form.password_confirm) {
      setError('Паролі не збігаються.')
      return
    }
    setBusy(true)
    try {
      await register({ ...form, email: form.email.trim() })
      navigate('/dashboard', { replace: true })
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Не вдалося створити обліковий запис.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthFrame title="Створіть обліковий запис" subtitle="Почніть організовувати навчання у StudyMe.">
      <form className="space-y-4" onSubmit={submit}>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-sm font-medium text-slate-700">Ім’я<input autoComplete="given-name" value={form.first_name} onChange={(event) => setField('first_name', event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 px-3.5 py-3 text-sm outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" /></label>
          <label className="block text-sm font-medium text-slate-700">Прізвище<input autoComplete="family-name" value={form.last_name} onChange={(event) => setField('last_name', event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 px-3.5 py-3 text-sm outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" /></label>
        </div>
        <label className="block text-sm font-medium text-slate-700">Електронна пошта<input type="email" autoComplete="email" required value={form.email} onChange={(event) => setField('email', event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 px-3.5 py-3 text-sm outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" placeholder="name@example.com" /></label>
        <label className="block text-sm font-medium text-slate-700">Пароль<input type="password" autoComplete="new-password" required minLength={8} value={form.password} onChange={(event) => setField('password', event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 px-3.5 py-3 text-sm outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" /></label>
        <label className="block text-sm font-medium text-slate-700">Підтвердження пароля<input type="password" autoComplete="new-password" required minLength={8} value={form.password_confirm} onChange={(event) => setField('password_confirm', event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 px-3.5 py-3 text-sm outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" /></label>
        <p className="text-xs leading-5 text-slate-500">Пароль має містити щонайменше 8 символів і пройти перевірки безпеки.</p>
        {error && <p role="alert" className="rounded-xl bg-rose-50 px-3.5 py-3 text-sm text-rose-700">{error}</p>}
        <button type="submit" disabled={busy} className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-950 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-900 disabled:cursor-wait disabled:opacity-65">
          {busy ? <><LoaderCircle size={17} className="animate-spin" /> Створюємо акаунт…</> : <>Зареєструватися <ArrowRight size={17} /></>}
        </button>
      </form>
      <p className="mt-6 text-center text-sm text-slate-500">Вже маєте акаунт? <Link to="/login" className="font-semibold text-blue-900 hover:underline">Увійти</Link></p>
    </AuthFrame>
  )
}
