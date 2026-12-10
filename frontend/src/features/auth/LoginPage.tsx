import { useState, type FormEvent } from 'react'
import { ArrowRight, LoaderCircle } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { getApiErrorMessage } from './authErrors'
import { AuthFrame } from './AuthFrame'
import { useAuth } from './useAuth'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login({ email: email.trim(), password })
      const destination = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ?? '/dashboard'
      navigate(destination, { replace: true })
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Не вдалося увійти. Перевірте введені дані.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthFrame title="З поверненням!" subtitle="Увійдіть у свій обліковий запис StudyMe.">
      <form className="space-y-5" onSubmit={submit}>
        <label className="block text-sm font-medium text-slate-700">
          Електронна пошта
          <input type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-3 text-sm outline-none transition placeholder:text-slate-400 focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" placeholder="name@example.com" />
        </label>
        <label className="block text-sm font-medium text-slate-700">
          Пароль
          <input type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-3 text-sm outline-none transition placeholder:text-slate-400 focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" placeholder="Ваш пароль" />
        </label>
        {error && <p role="alert" className="rounded-xl bg-rose-50 px-3.5 py-3 text-sm text-rose-700">{error}</p>}
        <button type="submit" disabled={busy} className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-950 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-900 disabled:cursor-wait disabled:opacity-65">
          {busy ? <><LoaderCircle size={17} className="animate-spin" /> Входимо…</> : <>Увійти <ArrowRight size={17} /></>}
        </button>
      </form>
      <p className="mt-6 text-center text-sm text-slate-500">Ще не маєте акаунта? <Link to="/register" className="font-semibold text-blue-900 hover:underline">Зареєструватися</Link></p>
    </AuthFrame>
  )
}
