import { useState, type FormEvent } from 'react'
import { LoaderCircle, ShieldAlert, Trash2, UserRoundCog } from 'lucide-react'
import { Modal } from '../../../components/ui/Modal'
import { useToast } from '../../../components/ui/useToast'
import { getApiErrorMessage } from '../../auth/authErrors'
import {
  useBlockAdminUser,
  useChangeAdminUserRole,
  useDeleteAdminUser,
  useUnblockAdminUser,
  useUpdateAdminUser,
} from '../adminQueries'
import type { AdminPermission, AdminRole, AdminUser } from '../adminApi'
import { roleLabels } from '../adminPresentation'

export type AdminUserAction = 'edit' | 'block' | 'unblock' | 'delete' | 'role'

const permissionLabels: { code: AdminPermission; label: string }[] = [
  { code: 'view_admin_dashboard', label: 'Перегляд Dashboard' },
  { code: 'view_users', label: 'Перегляд користувачів' },
  { code: 'manage_users', label: 'Редагування користувачів' },
  { code: 'block_users', label: 'Блокування користувачів' },
  { code: 'delete_users', label: 'Видалення користувачів' },
  { code: 'view_audit_logs', label: 'Перегляд журналу' },
  { code: 'manage_admin_roles', label: 'Керування ролями' },
]

export function AdminUserActionDialog({ action, user, onClose, onCompleted }: { action: AdminUserAction; user: AdminUser; onClose: () => void; onCompleted?: () => void }) {
  const toast = useToast()
  const update = useUpdateAdminUser()
  const block = useBlockAdminUser()
  const unblock = useUnblockAdminUser()
  const remove = useDeleteAdminUser()
  const changeRole = useChangeAdminUserRole()
  const [values, setValues] = useState({ email: user.email, first_name: user.first_name, last_name: user.last_name, reason: '', confirmation_email: '' })
  const [role, setRole] = useState<AdminRole>(user.role)
  const [permissions, setPermissions] = useState<AdminPermission[]>(user.permissions ?? [])
  const [error, setError] = useState('')
  const busy = update.isPending || block.isPending || unblock.isPending || remove.isPending || changeRole.isPending

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    try {
      if (action === 'edit') {
        await update.mutateAsync({ id: user.id, email: values.email, first_name: values.first_name, last_name: values.last_name, reason: values.reason })
        toast('Дані користувача збережено.')
      } else if (action === 'block') {
        await block.mutateAsync({ id: user.id, reason: values.reason })
        toast('Обліковий запис заблоковано.')
      } else if (action === 'unblock') {
        await unblock.mutateAsync({ id: user.id, reason: values.reason })
        toast('Обліковий запис розблоковано.')
      } else if (action === 'delete') {
        await remove.mutateAsync({ id: user.id, confirmation_email: values.confirmation_email, reason: values.reason })
        toast('Обліковий запис остаточно видалено.')
      } else {
        await changeRole.mutateAsync({ id: user.id, role, permissions: role === 'admin' ? permissions : [], reason: values.reason })
        toast('Роль і адміністративні права оновлено.')
      }
      onCompleted?.()
      onClose()
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Не вдалося виконати адміністративну дію.'))
    }
  }

  const title = {
    edit: 'Редагувати користувача',
    block: 'Заблокувати користувача?',
    unblock: 'Розблокувати користувача?',
    delete: 'Остаточно видалити акаунт?',
    role: 'Змінити адміністративну роль',
  }[action]

  return <Modal title={title} onClose={() => { if (!busy) onClose() }} size="max-w-xl">
    <form onSubmit={submit} className="space-y-4">
      <p className="text-sm text-slate-500">{user.email} · ID {user.id}</p>
      {action === 'edit' && <>
        <Field label="Email" value={values.email} onChange={(email) => setValues({ ...values, email })} type="email" required />
        <div className="grid gap-4 sm:grid-cols-2"><Field label="Ім’я" value={values.first_name} onChange={(first_name) => setValues({ ...values, first_name })} /><Field label="Прізвище" value={values.last_name} onChange={(last_name) => setValues({ ...values, last_name })} /></div>
        <p className="text-xs text-slate-500">Пароль адміністративна форма не змінює.</p>
        <Field label="Причина зміни (необов’язково)" value={values.reason} onChange={(reason) => setValues({ ...values, reason })} />
      </>}
      {action === 'block' && <>
        <div className="flex gap-3 rounded-xl bg-amber-50 p-4 text-sm leading-6 text-amber-900"><ShieldAlert className="mt-0.5 shrink-0" size={18} /><p>Користувач втратить доступ до входу, старих access-токенів і приватних API, доки адміністратор не розблокує акаунт.</p></div>
        <Field label="Причина блокування" value={values.reason} onChange={(reason) => setValues({ ...values, reason })} required />
      </>}
      {action === 'unblock' && <><p className="rounded-xl bg-emerald-50 p-4 text-sm leading-6 text-emerald-800">Користувач зможе знову входити до StudyMe. Попередні записи про блокування залишаться в журналі.</p><Field label="Причина розблокування (необов’язково)" value={values.reason} onChange={(reason) => setValues({ ...values, reason })} /></>}
      {action === 'delete' && <>
        <div className="flex gap-3 rounded-xl bg-rose-50 p-4 text-sm leading-6 text-rose-800"><Trash2 className="mt-0.5 shrink-0" size={18} /><p>Ви остаточно видалите обліковий запис та пов’язані навчальні дані. Цю дію неможливо скасувати. Запис журналу збереже ID та email цільового користувача.</p></div>
        <Field label={`Введіть email: ${user.email}`} value={values.confirmation_email} onChange={(confirmation_email) => setValues({ ...values, confirmation_email })} type="email" required />
        <Field label="Причина видалення" value={values.reason} onChange={(reason) => setValues({ ...values, reason })} required />
      </>}
      {action === 'role' && <>
        <label className="block text-sm font-medium text-slate-700">Роль<select value={role} onChange={(event) => setRole(event.target.value as AdminRole)} className={inputClass}><option value="user">{roleLabels.user}</option><option value="admin">{roleLabels.admin}</option><option value="superuser">{roleLabels.superuser}</option></select></label>
        {role === 'admin' && <fieldset className="rounded-xl border border-slate-200 p-4"><legend className="px-1 text-sm font-semibold text-slate-800">Дозволи адміністратора</legend><div className="grid gap-2 sm:grid-cols-2">{permissionLabels.map(({ code, label }) => <label key={code} className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={permissions.includes(code)} onChange={(event) => setPermissions((current) => event.target.checked ? [...current, code] : current.filter((value) => value !== code))} className="size-4 rounded border-slate-300 accent-violet-800" />{label}</label>)}</div></fieldset>}
        <Field label="Причина зміни ролі" value={values.reason} onChange={(reason) => setValues({ ...values, reason })} required />
      </>}
      {error && <p role="alert" className="rounded-xl bg-rose-50 px-3.5 py-3 text-sm text-rose-700">{error}</p>}
      <div className="flex justify-end gap-3 pt-2"><button type="button" disabled={busy} onClick={onClose} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700">Скасувати</button><button type="submit" disabled={busy} className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60 ${action === 'delete' || action === 'block' ? 'bg-rose-700 hover:bg-rose-800' : 'bg-violet-800 hover:bg-violet-900'}`}>{busy ? <LoaderCircle size={16} className="animate-spin" /> : action === 'role' ? <UserRoundCog size={16} /> : null}{busy ? 'Виконуємо…' : action === 'delete' ? 'Видалити назавжди' : action === 'block' ? 'Заблокувати' : action === 'unblock' ? 'Розблокувати' : action === 'role' ? 'Зберегти роль' : 'Зберегти зміни'}</button></div>
    </form>
  </Modal>
}

function Field({ label, value, onChange, type = 'text', required = false }: { label: string; value: string; onChange: (value: string) => void; type?: string; required?: boolean }) {
  return <label className="block text-sm font-medium text-slate-700">{label}<input type={type} required={required} value={value} onChange={(event) => onChange(event.target.value)} className={inputClass} /></label>
}

const inputClass = 'mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none focus:border-violet-700 focus:ring-4 focus:ring-violet-900/10'
