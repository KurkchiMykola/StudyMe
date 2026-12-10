import { ArrowRight, BookOpen, CalendarDays, CheckCircle2, Clock3, LineChart, ShieldCheck, Sparkles, Target } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../features/auth/useAuth'

const capabilities = [
  { icon: BookOpen, title: 'Предмети й завдання', text: 'Тримайте навчальні матеріали, дедлайни та пріоритети в одному просторі.' },
  { icon: Sparkles, title: 'Персональний план', text: 'Оптимізатор розподілить завдання у межах доступного часу та термінів.' },
  { icon: CalendarDays, title: 'Зручний календар', text: 'Керуйте навчальними сесіями та переносіть їх у своєму розкладі.' },
  { icon: LineChart, title: 'Зрозумілий прогрес', text: 'Порівнюйте заплановану роботу з фактично завершеними сесіями.' },
]

const steps = [
  { number: '01', title: 'Додайте предмети й завдання', text: 'Вкажіть оцінку часу, пріоритет і дедлайни.' },
  { number: '02', title: 'Налаштуйте доступність', text: 'Задайте звичний графік і винятки на окремі дні.' },
  { number: '03', title: 'Створіть навчальний план', text: 'Перегляньте результат оптимізації та активуйте його.' },
]

export function LandingPage() {
  const { user } = useAuth()
  const startPath = user ? '/dashboard' : '/register'
  const signInPath = user ? '/dashboard' : '/login'

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="border-b border-slate-100 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4 sm:px-8">
          <Link to="/" className="flex items-center gap-3" aria-label="StudyMe — на головну"><span className="grid size-10 place-items-center rounded-xl bg-blue-950 text-white"><BookOpen size={20} /></span><span className="text-lg font-bold tracking-tight">StudyMe</span></Link>
          <nav aria-label="Головна сторінки" className="flex items-center gap-3"><a href="#features" className="hidden text-sm font-medium text-slate-600 hover:text-blue-950 sm:block">Можливості</a><Link to={signInPath} className="rounded-xl px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">Увійти</Link><Link to={startPath} className="rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-900">Почати</Link></nav>
        </div>
      </header>

      <main>
        <section className="overflow-hidden bg-[#f5f7fb]">
          <div className="mx-auto grid max-w-7xl items-center gap-12 px-5 py-16 sm:px-8 sm:py-24 lg:grid-cols-[1.05fr_0.95fr] lg:py-28">
            <div className="max-w-2xl">
              <span className="inline-flex items-center gap-2 rounded-full border border-blue-100 bg-white px-3.5 py-1.5 text-xs font-semibold text-blue-900"><Sparkles size={14} /> Персональне планування навчання</span>
              <h1 className="mt-6 text-4xl font-bold leading-[1.1] tracking-tight text-slate-950 sm:text-5xl lg:text-6xl">Навчайся продуктивніше. <span className="text-blue-900">Плануй розумніше</span></h1>
              <p className="mt-6 max-w-xl text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">StudyMe допомагає організувати навчання, контролювати дедлайни та створювати персональні навчальні плани за допомогою математичної оптимізації.</p>
              <div className="mt-8 flex flex-wrap gap-3"><Link to={startPath} className="inline-flex items-center gap-2 rounded-xl bg-blue-950 px-5 py-3 text-sm font-semibold text-white shadow-sm hover:bg-blue-900">Почати планування <ArrowRight size={17} /></Link><Link to={signInPath} className="rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-700 hover:border-slate-400 hover:bg-slate-50">Увійти</Link></div>
              <div className="mt-8 flex flex-wrap gap-x-5 gap-y-2 text-sm text-slate-500"><span className="inline-flex items-center gap-2"><CheckCircle2 size={16} className="text-emerald-600" />Ваш власний графік</span><span className="inline-flex items-center gap-2"><CheckCircle2 size={16} className="text-emerald-600" />Контроль дедлайнів</span></div>
            </div>
            <div className="relative mx-auto w-full max-w-xl lg:ml-auto">
              <div className="absolute -inset-8 rounded-[3rem] bg-blue-100/70 blur-3xl" />
              <div className="relative rounded-3xl border border-slate-200 bg-white p-5 shadow-xl shadow-blue-950/5 sm:p-7">
                <div className="flex items-center justify-between border-b border-slate-100 pb-5"><div><p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Приклад навчального плану</p><p className="mt-1 text-lg font-bold text-slate-900">Розклад на тиждень</p></div><span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-800">Ілюстрація</span></div>
                <div className="mt-5 space-y-3">
                  <PreviewSession time="09:00 — 10:30" name="Лінійна алгебра" subject="Власні значення та вектори" color="bg-blue-800" />
                  <PreviewSession time="11:00 — 12:00" name="Програмування" subject="Практична робота № 4" color="bg-violet-600" />
                  <PreviewSession time="14:00 — 15:30" name="Англійська мова" subject="Підготовка до тесту" color="bg-emerald-600" />
                </div>
                <p className="mt-5 rounded-xl bg-slate-50 px-4 py-3 text-xs leading-5 text-slate-500">Приклад вигляду календаря. Ваші предмети та розклад з’являться після входу до акаунта.</p>
              </div>
            </div>
          </div>
        </section>

        <section id="features" className="mx-auto max-w-7xl px-5 py-16 sm:px-8 sm:py-20">
          <div className="mx-auto max-w-2xl text-center"><p className="text-sm font-semibold text-blue-800">Навчання під контролем</p><h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">Усе потрібне для системного навчання</h2><p className="mt-4 leading-7 text-slate-600">Плануйте з урахуванням власного ритму, а прогрес оцінюйте за фактичними результатами.</p></div>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{capabilities.map(({ icon: Icon, title, text }) => <article key={title} className="rounded-2xl border border-slate-200 bg-white p-5 transition hover:border-blue-200 hover:shadow-md"><span className="grid size-11 place-items-center rounded-xl bg-blue-50 text-blue-950"><Icon size={20} /></span><h3 className="mt-4 font-bold text-slate-900">{title}</h3><p className="mt-2 text-sm leading-6 text-slate-600">{text}</p></article>)}</div>
        </section>

        <section className="bg-[#f5f7fb] px-5 py-16 sm:px-8 sm:py-20">
          <div className="mx-auto max-w-7xl"><div className="mx-auto max-w-2xl text-center"><p className="text-sm font-semibold text-blue-800">Як працює StudyMe</p><h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">Від завдань до чіткого плану</h2></div><div className="mt-10 grid gap-5 md:grid-cols-3">{steps.map((step) => <article key={step.number} className="rounded-2xl border border-slate-200 bg-white p-6"><p className="text-sm font-bold tracking-wider text-blue-700">{step.number}</p><h3 className="mt-3 text-lg font-bold text-slate-900">{step.title}</h3><p className="mt-2 text-sm leading-6 text-slate-600">{step.text}</p></article>)}</div></div>
        </section>

        <section className="mx-auto grid max-w-7xl gap-10 px-5 py-16 sm:px-8 sm:py-20 lg:grid-cols-2 lg:items-center">
          <div><p className="text-sm font-semibold text-blue-800">Ваш темп — ваші правила</p><h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">Більше ясності в кожному навчальному тижні</h2><ul className="mt-6 space-y-4 text-sm leading-6 text-slate-600"><Benefit icon={Target} text="Пріоритети та дедлайни видно в одному місці." /><Benefit icon={Clock3} text="Розклад враховує доступний час і перерви." /><Benefit icon={ShieldCheck} text="Особистий навчальний простір доступний лише вам." /></ul></div>
          <div className="rounded-3xl bg-blue-950 p-7 text-white sm:p-10"><p className="text-sm font-semibold text-blue-200">Почніть із простого кроку</p><h3 className="mt-3 text-2xl font-bold">Створіть план, який відповідає вашому життю.</h3><p className="mt-3 text-sm leading-6 text-blue-100">Додайте навчальні завдання, задайте доступність і перегляньте запропонований розклад.</p><Link to={startPath} className="mt-6 inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-blue-950 hover:bg-blue-50">Почати планування <ArrowRight size={16} /></Link></div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white"><div className="mx-auto flex max-w-7xl flex-col gap-3 px-5 py-6 text-sm text-slate-500 sm:flex-row sm:items-center sm:justify-between sm:px-8"><Link to="/" className="font-bold text-slate-900">StudyMe</Link><p>Навчальний простір для планування з розумом.</p><div className="flex gap-4"><Link to={signInPath} className="hover:text-blue-950">Увійти</Link><Link to={startPath} className="hover:text-blue-950">Реєстрація</Link></div></div></footer>
    </div>
  )
}

function PreviewSession({ time, name, subject, color }: { time: string; name: string; subject: string; color: string }) {
  return <div className="flex items-center gap-3 rounded-xl border border-slate-100 p-3"><span className={`h-10 w-1.5 shrink-0 rounded-full ${color}`} /><div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-slate-900">{name}</p><p className="mt-0.5 truncate text-xs text-slate-500">{subject}</p></div><span className="shrink-0 text-[11px] font-medium text-slate-500">{time}</span></div>
}

function Benefit({ icon: Icon, text }: { icon: typeof Target; text: string }) { return <li className="flex items-start gap-3"><span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg bg-blue-50 text-blue-900"><Icon size={16} /></span><span>{text}</span></li> }
