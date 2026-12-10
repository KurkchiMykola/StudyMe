# StudyMe

StudyMe — вебзастосунок для організації навчання. Він допомагає вести предмети й завдання, задавати доступні години, будувати оптимізовані навчальні плани та стежити за заняттями, календарем і прогресом.

## Можливості

- Реєстрація та вхід за email із JWT access token і HttpOnly refresh cookie.
- Особистий профіль, навчальні ліміти, часовий пояс і графік доступності з винятками.
- Предмети, завдання, дедлайни, пріоритети та статуси.
- Планування через незалежний PuLP оптимізатор; плани зберігаються як чернетки до явної активації.
- Календар із ручними та плановими сесіями, перенесенням і фіксацією фактичного часу.
- Dashboard та аналітика на даних Backend.
- Окрема React Admin Panel та Django Admin для технічного адміністрування.
- Ідемпотентна команда демонстраційних даних `seed_demo`.

## Технологічний стек

- Backend: Python 3.12+, Django 5.2, Django REST Framework, Simple JWT, django-cors-headers, django-environ, PuLP/CBC.
- Дані: PostgreSQL і Django ORM.
- Frontend: React, TypeScript, Vite, Tailwind CSS 4, React Router, TanStack Query, Axios, Recharts, FullCalendar, Lucide React, React Hook Form і Zod.
- Docker не потрібний: локальний Backend підключається до встановленого PostgreSQL.

## Архітектура та структура

Frontend звертається до REST API через спільний Axios-клієнт; серверний стан веде TanStack Query. Django views обробляють HTTP та дозволи, а предметні сценарії винесені в сервіси. PostgreSQL — основне сховище.

Оптимізатор розміщений у `backend/apps/planning/optimization/`. Він приймає звичайні Python dataclasses, не імпортує Django й не працює з БД. Сервіс планування перетворює ORM-записи на вхідні структури та зберігає результат окремо.

```text
backend/
  config/                     Налаштування Django, URL, ASGI/WSGI
  apps/
    accounts/                 Користувачі, профіль, JWT
    subjects/                 Предмети
    tasks/                    Завдання
    availability/             Тижневі правила, винятки, розрахунок доступності
    planning/                 Плани, сесії, ізольований optimization/
    analytics/                Dashboard та аналітичні API
    adminpanel/               Admin API, permissions, сервіси, аудит
    common/                   Спільна інфраструктура та seed_demo
frontend/
  src/api/                    Централізований API-клієнт
  src/components/             Спільні Layout та UI
  src/features/               Auth, календар, оптимізація, адмінка й API-модулі
  src/pages/                  Сторінки кабінету
docs/                         Архітектура, БД, API, модель, roadmap і demo-сценарій
```

Докладніше: [архітектура](docs/ARCHITECTURE.md), [модель даних](docs/DATABASE.md), [API](docs/API.md), [математична модель](docs/MATHEMATICAL_MODEL.md), [демонстраційний сценарій](docs/DEMO.md).

## Передумови

- Python 3.12 або 3.13.
- PostgreSQL 15+ із запущеною службою та роллю, яка може створювати/використовувати базу.
- Node.js 24 та npm 11 рекомендовані для версій залежностей цього репозиторію.
- Solver CBC, сумісний із встановленою версією PuLP. Перевірка оптимізатора наведена нижче.

## Налаштування PostgreSQL та `.env`

В корені репозиторію створіть локальний `.env` на основі прикладу:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Перевірте локальні значення `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, CORS/CSRF origins і параметри `POSTGRES_*`. Не комітьте `.env`. Для локальної розробки за замовчуванням очікується PostgreSQL на `127.0.0.1:5432`, база `studyme`, користувач `postgres`; встановіть пароль відповідно до вашого локального PostgreSQL.

Якщо база ще не створена, виконайте команду після запуску PostgreSQL:

```powershell
createdb -U postgres -h 127.0.0.1 -p 5432 studyme
```

Linux/macOS:

```bash
createdb -U postgres -h 127.0.0.1 -p 5432 studyme
```

Якщо команда `createdb` не знайдена, додайте директорію PostgreSQL `bin` у `PATH` або створіть базу через pgAdmin. База `studyme` окрема; налаштування не повинні вказувати на бази інших проєктів.

## Встановлення Backend

У Windows PowerShell, з кореня репозиторію:

```powershell
Set-Location .\backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Якщо Python 3.12 не встановлений, використайте встановлену сумісну версію, наприклад `py -3.13 -m venv .venv`.

Linux/macOS:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Після встановлення залишайте активоване середовище в цьому вікні термінала.

## Міграції, адміністратор і демонстраційні дані

Команди виконуються з `backend/` та активованим Python environment:

```powershell
python manage.py check
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo
```

`createsuperuser` окремо створює адміністратора й запитує пароль інтерактивно. `seed_demo` створює звичайний навчальний акаунт, його предмети, завдання, доступність, сесії та чернетку оптимізації. Для першого запуску введіть пароль у прихованому prompt; для автоматизованого локального запуску підтримується `STUDYME_DEMO_PASSWORD`. Команда не створює адміністратора; повторний запуск оновлює позначені демонстраційні записи та не дублює їх. Деталі й сценарій захисту — у [docs/DEMO.md](docs/DEMO.md).

## Запуск системи

### Backend

У PowerShell або окремому терміналі Linux/macOS, у папці `backend/`:

```powershell
python manage.py runserver 127.0.0.1:8000
```

Перевірка доступності Backend і бази: `http://127.0.0.1:8000/api/health/`.

### Frontend

В іншому вікні термінала:

```powershell
Set-Location .\frontend
npm ci
npm run dev
```

Linux/macOS:

```bash
cd frontend
npm ci
npm run dev
```

Відкрийте адресу Vite, зазвичай `http://localhost:5173/`. Вхід: `/login`, реєстрація: `/register`. У конфігурації розробки Vite проксіює `/api` до `http://127.0.0.1:8000`. Якщо Backend працює за іншою адресою, оновіть proxy у `frontend/vite.config.ts` або налаштуйте `VITE_API_BASE_URL` відповідно до середовища.

## Основні маршрути та API

- Публічні сторінки: `/`, `/login`, `/register`.
- Кабінет: `/dashboard`, `/subjects`, `/tasks`, `/calendar`, `/optimization`, `/analytics`, `/settings`.
- Адміністративна панель: `/admin-panel`, `/admin-panel/users`, `/admin-panel/users/:id`, `/admin-panel/audit-log`.
- Перевірка з’єднання Frontend–Backend: `/api-check`.
- Основний API префікс: `/api/v1/`; Admin API: `/api/admin/`; health-check: `/api/health/`; події календаря: `/api/calendar/events/`.

Повний контракт, фільтри, поля запитів/відповідей і permissions описані в [docs/API.md](docs/API.md).

## Математична модель

PuLP будує ILP-модель на часових слотах по 30 хвилин. Бінарна змінна `x_it` призначає слот завданню, `z_i` позначає повністю заплановане завдання. Цільова функція враховує ваги пріоритету й терміновості та помірний бонус за повне планування. Обмеження враховують доступність, дедлайни, залишок завдання, фіксовані сесії, денне навантаження та глобальні перерви. План спершу зберігається як чернетка й активується лише після окремого підтвердження.

Деталі формул, обмежень і статусів Solver — у [docs/MATHEMATICAL_MODEL.md](docs/MATHEMATICAL_MODEL.md).

## Адміністративна панель

Django Admin (`/admin/`) призначений для технічного управління моделями та правами; React Admin Panel (`/admin-panel`) — для перегляду статистики, користувачів, агрегованої активності й незмінного журналу подій. API перевіряє permissions незалежно від Frontend. Заблокований акаунт втрачає доступ, зокрема зі старими access tokens. Ролі адміністраторів змінює лише суперкористувач. Не створюйте стандартний акаунт чи відомий пароль адміністратора.

## Перевірки та тести

Backend — із `backend/` та активованим середовищем:

```powershell
python manage.py check
python manage.py test
python -m unittest apps.planning.optimization.test_optimization -v
```

Математичні unit-тести можна запускати окремо без Django й PostgreSQL; повний Backend test suite потребує доступної тестової PostgreSQL.

Frontend — із `frontend/`:

```powershell
npm test
npm run typecheck
npm run lint
npm run build
```

Дивіться [AGENTS.md](AGENTS.md) перед змінами. Всі сторінки мають обробляти стани завантаження, помилки та порожніх даних, а приватний доступ завжди перевіряється на Backend.
