# Контракт REST API StudyMe

Базовий префікс предметних endpoints: `/api/v1`; інфраструктурний health-check — `/api/health/`. Формат запитів і відповідей — JSON. Авторизація, предмети, завдання, доступність, плани, навчальні сесії та аналітика реалізовані.

## Інфраструктура

| Метод | Endpoint | Призначення |
|---|---|---|
| `GET` | `/api/health/` | Перевірка Backend і доступності PostgreSQL; 200 або 503 |

## Авторизація та профіль

| Метод | Endpoint | Призначення |
|---|---|---|
| `GET` | `/api/v1/auth/csrf/` | Видає CSRF cookie й токен для захищених cookie запитів |
| `POST` | `/api/v1/auth/register/` | Створення користувача; повертає access та профіль, встановлює refresh cookie |
| `POST` | `/api/v1/auth/login/` | Вхід за email і паролем; повертає access та профіль, встановлює refresh cookie |
| `POST` | `/api/v1/auth/refresh/` | Обертає refresh cookie та повертає новий access token |
| `POST` | `/api/v1/auth/logout/` | Відкликає refresh cookie й очищає її; повторний вихід безпечний |
| `GET` | `/api/v1/auth/me/` | Дані поточного користувача та його профіль |
| `PATCH` | `/api/v1/auth/me/` | Оновлення імені, прізвища, часового поясу, лімітів і ваг планування |
| `POST` | `/api/v1/auth/change-password/` | Перевіряє поточний пароль, змінює пароль і відкликає refresh токени |
| `DELETE` | `/api/v1/auth/delete-account/` | Видаляє акаунт і його дані після перевірки поточного пароля |

Запити реєстрації й входу мають тіло JSON. Реєстрація приймає `email`, `password`, `password_confirm` та необов'язкові `first_name`, `last_name`. Вхід приймає `email` і `password`. Успішна відповідь містить `{ "access": "…", "user": { "id", "email", "first_name", "last_name", "date_joined", "is_staff", "is_superuser", "profile" } }`. `is_staff` та `is_superuser` — тільки read-only інформація для інтерфейсу; права кожного admin endpoint перевіряє Backend. Публічна реєстрація та оновлення профілю не змінюють ці прапорці. Refresh token не повертається в JSON.

Refresh token зберігається в cookie `studyme_refresh` з прапорцями `HttpOnly`, `SameSite=Lax`, шляхом `/api/v1/auth/` і `Secure` поза режимом DEBUG. Access token має короткий строк дії та зберігається Frontend лише в пам'яті процесу вкладки. Після перезавантаження Frontend відновлює сесію через refresh cookie.

Перед `POST` до `register`, `login`, `refresh`, `logout` або `change-password` клієнт отримує `csrfToken` через `GET /api/v1/auth/csrf/` і надсилає його в заголовку `X-CSRFToken`. Cookie передається з credentials. У локальному режимі Vite проксуює `/api` до Django як same-origin запит; для окремо розгорнутих origin налаштовуються CORS із credentials і довірене CSRF-джерело. Виклики `me` вимагають заголовок `Authorization: Bearer <access>`.

`PATCH /api/v1/auth/me/` приймає будь-яку підмножину `first_name`, `last_name`, `timezone`, `max_daily_minutes`, `max_session_minutes`, `default_priority_weight`, `default_urgency_weight`. `max_session_minutes` не може перевищувати `max_daily_minutes`; ваги від 0 до 1 мають у сумі дорівнювати 1. Зміна пароля приймає `current_password`, `new_password`, `new_password_confirm`; після успіху refresh cookie відкликається, а користувач має увійти повторно. Видалення акаунта також захищене CSRF. Помилки валідації повертають `400`, неправильні облікові дані або прострочений refresh — `401`, відсутній CSRF — `403`.

## Предмети

| Метод | Endpoint | Призначення |
|---|---|---|
| `GET` | `/api/v1/subjects/` | Сторінковий список власних предметів із кількістю завдань та прогресом |
| `POST` | `/api/v1/subjects/` | Створення предмета |
| `GET` | `/api/v1/subjects/{id}/` | Деталі предмета та агрегований прогрес |
| `PATCH`/`PUT` | `/api/v1/subjects/{id}/` | Редагування власного предмета |
| `DELETE` | `/api/v1/subjects/{id}/` | Видалення предмета, якщо немає завдань; інакше `409` |

Пошук списку приймає `search` (назва, викладач, опис); сортування — `ordering` (`name`, `created_at`, `updated_at`). Відповідь містить `task_count`, `active_task_count`, `completed_task_count`, `progress_percent`. Прогрес — виконані завдання поділені на всі неархівовані, округлення до цілого; для предмета без таких завдань — 0%. Назва обов'язкова й унікальна без урахування регістру в межах власника. Колір має формат `#RRGGBB`.

## Завдання

| Метод | Endpoint | Призначення |
|---|---|---|
| `GET` | `/api/v1/tasks/` | Сторінковий список із фільтрами, пошуком і сортуванням |
| `POST` | `/api/v1/tasks/` | Створення завдання |
| `GET` | `/api/v1/tasks/{id}/` | Деталі власного завдання, предмет, фактичний час та кількість навчальних сесій |
| `PATCH`/`PUT` | `/api/v1/tasks/{id}/` | Редагування власного завдання |
| `DELETE` | `/api/v1/tasks/{id}/` | Видалення лише завдання без навчальних сесій; інакше `409` |
| `POST` | `/api/v1/tasks/{id}/status/` | Зміна статусу через `{ "status": "new|in_progress|completed|archived" }` |
| `POST` | `/api/v1/tasks/{id}/complete/` | Позначення завдання виконаним |

Параметри списку: `search` шукає в назві, описі та предметі; `subject` — ID предмета; `status` — допустимий статус; `priority` — 1–5; `overdue=true|false`; `ordering` — одне з `title`, `deadline`, `priority`, `status`, `created_at`, `updated_at`, `estimated_remaining_minutes` із необов'язковим `-` для спадного порядку. `page` і `page_size` задають пагінацію (20 за замовчуванням, максимум 100).

`title` обов'язкова. `subject` має належати поточному користувачу. `estimated_remaining_minutes` має бути додатною та кратною 30 хвилинам. `priority` обмежений 1–5; `deadline` необов'язковий, але якщо заданий, повинен мати часовий пояс. Простроченість обчислюється сервером для завдань із минулим дедлайном, крім `completed` та `archived`. Видалення не прибирає сесії: `409` означає, що завдання має історію, яку потрібно зберегти.

## Доступність

| Метод | Endpoint | Призначення |
|---|---|---|
| `GET` | `/availability/rules/` | Список регулярних правил поточного користувача |
| `POST` | `/availability/rules/` | Створення правила |
| `GET` | `/availability/rules/{id}/` | Перегляд правила |
| `PATCH` | `/availability/rules/{id}/` | Редагування правила |
| `DELETE` | `/availability/rules/{id}/` | Видалення правила |
| `GET` | `/availability/exceptions/` | Список винятків, з опційним фільтром дат |
| `POST` | `/availability/exceptions/` | Створення винятку |
| `PATCH` | `/availability/exceptions/{id}/` | Редагування винятку |
| `DELETE` | `/availability/exceptions/{id}/` | Видалення винятку |
| `GET` | `/availability/slots/?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` | Обчислення всіх доступних проміжків на включний період (не більше 366 календарних днів) |

Обидва CRUD списки сторінкові та доступні лише власнику. У регулярному правилі `weekday` — число 0–6, де понеділок = 0; `start_time` і `end_time` задаються як `HH:MM` у часовому поясі профілю з точністю до хвилини. `end_time` має бути пізніше за `start_time`; активні інтервали одного дня не перетинаються. День без активних правил є вихідним. Для редагування доступні `weekday`, `start_time`, `end_time`, `is_active`.

Винятки приймають `date`, `type` (`replace`, `add`, `block`), `start_time`, `end_time`, необов'язковий `description` та `is_all_day`. Якщо `is_all_day=true`, `type` має бути `block` і час початку/кінця не потрібен; Backend зберігає канонічний повноденний інтервал. На кожній даті застосовується порядок: `replace` замінює стандартний графік, потім `add` доповнює його, потім `block` віднімає час. Винятки одного типу на дату не перетинаються. Список винятків можна фільтрувати параметрами `start_date` та `end_date` окремо або разом.

Відповідь `GET /availability/slots/` має форму `{ "timezone": "Europe/Kyiv", "start_date": "…", "end_date": "…", "total_minutes": 360, "intervals": [{ "start_at": "2026-12-07T09:00:00+02:00", "end_at": "2026-12-07T12:00:00+02:00", "duration_minutes": 180 }] }`. Дати включні. Ті самі інтервали доступні напряму в Python через `apps.availability.services.get_user_available_intervals(user, start_date, end_date)`, який повертає timezone-aware `AvailableInterval` об'єкти й призначений для використання майбутнім planner/optimizer adapter.

## Плани

| Метод | Endpoint | Призначення |
|---|---|---|
| `GET` | `/plans/` | Пагінований список власних планів та їхніх статусів |
| `POST` | `/plans/optimize/` | Розрахунок та створення чернетки плану |
| `GET` | `/plans/{id}/` | Результат, діагностика та сесії плану |
| `POST` | `/plans/{id}/activate/` | Перевірка актуальності й транзакційна активація |
| `POST` | `/plans/{id}/archive/` | Архівація плану зі збереженням сесій |
| `DELETE` | `/plans/{id}/` | Видалення лише чернетки та її згенерованих сесій |

Усі запити нижче потребують `Authorization: Bearer <access-token>`. Період задається датами користувача в його часовому поясі; якщо його не вказати, Backend використовує сьогодні та наступні 13 днів (14 календарних днів). Максимум — 90 календарних днів. `optimization_settings` необов'язковий: `alpha` і `beta` за замовчуванням беруться з профілю (`0.6` і `0.4` для нового користувача), `time_limit_seconds=10`, а денні обмеження — з профілю користувача. Можна передати `max_daily_minutes` і `max_session_minutes` для налаштування конкретного плану; максимальна тривалість сесії не може перевищувати денний ліміт. Сума ваг має дорівнювати 1.

### Генерація плану

`POST /api/v1/plans/optimize/`

```json
{
  "start_date": "2026-12-11",
  "end_date": "2026-12-24",
  "optimization_settings": {
    "alpha": 0.6,
    "beta": 0.4,
    "time_limit_seconds": 10,
    "max_daily_minutes": 240,
    "max_session_minutes": 90
  }
}
```

Успішний розрахунок повертає `201 Created` з планом `draft`. Наприклад, скорочена відповідь:

```json
{
  "id": 42,
  "start_date": "2026-12-11",
  "end_date": "2026-12-24",
  "status": "draft",
  "optimizer_status": "succeeded",
  "objective_value": "3.650000",
  "planned_minutes": 60,
  "session_count": 1,
  "optimization_settings": {
    "alpha": 0.6,
    "beta": 0.4,
    "time_limit_seconds": 10.0,
    "max_daily_minutes": 240,
    "max_session_minutes": 90
  },
  "calculation_summary": {
    "solver_status": "optimal",
    "solver_message": "Optimal solution found",
    "scheduled_tasks": [
      {
        "task_id": 8,
        "title": "Вправи",
        "required_minutes": 60,
        "planned_minutes": 60,
        "remaining_minutes": 0,
        "status": "scheduled",
        "diagnostic_codes": []
      }
    ],
    "partially_scheduled_tasks": [],
    "unscheduled_tasks": [],
    "total_planned_minutes": 60,
    "daily_load": [],
    "diagnostics": []
  },
  "sessions": [
    {
      "id": 103,
      "task_id": 8,
      "task_title": "Вправи",
      "plan_id": 42,
      "start_at": "2026-12-11T09:00:00+02:00",
      "end_at": "2026-12-11T10:00:00+02:00",
      "duration_minutes": 60,
      "actual_duration_minutes": null,
      "status": "planned",
      "source": "optimizer",
      "notes": ""
    }
  ]
}
```

В `calculation_summary.diagnostics` кожен запис має `code`, зрозуміле `message`, необов'язковий `task_id`, `severity` і додаткові `details`. Наприклад, `no_availability` означає, що в періоді не знайдено доступного часу; це окремий результат математичної моделі, а не помилка solver. Незаплановані й частково заплановані завдання мають власні `diagnostic_codes`. Статуси solver `infeasible` і `not_solved` також створюють чернетку з діагностикою, але без StudySession; активувати таку чернетку не можна.

Створення чернетки не змінює чинний активний план. Згенеровані сесії мають `source=optimizer` і не потрапляють до активного календаря до активації плану.

### Перегляд результату

`GET /api/v1/plans/42/` повертає ту саму структуру плану, сесій і розрахунку, що й генерація. Список `GET /api/v1/plans/` є сторінковим і містить `count`, `next`, `previous` та `results`; кожен елемент показує діапазон, статуси, значення цілі, сумарні заплановані хвилини, кількість сесій і кількість повністю або частково запланованих завдань (`scheduled_task_count`).

### Активація плану

`POST /api/v1/plans/42/activate/` приймає порожнє тіло. Backend у транзакції перевіряє власника, статус `draft`, результат solver, цілісність згенерованих сесій, майбутній час, конфлікти з ручними сесіями та відбиток вхідних даних. Після цього старий активний план архівується, а новий активується. Відповідь `200 OK` має повну структуру плану зі статусом `active` і полем `activated_at`.

Якщо джерельні дані застаріли або з'явився конфлікт часу, повертається `409 Conflict`; транзакція відкочується, тож старий активний план лишається активним. Чужий ID повертає `404`.

### Історія, архівація та видалення

`GET /api/v1/plans/?page=1` повертає лише плани поточного користувача разом зі статусами `draft`, `active`, `completed` або `archived`. Чернетку можна видалити через `DELETE /api/v1/plans/{id}/`; разом із нею видаляються лише її згенеровані чернеткові сесії. Активні та архівовані плани видалити цим endpoint не можна. `POST /api/v1/plans/{id}/archive/` архівує план, не видаляючи навчальну історію. Операція над планом у забороненому стані повертає `409`.

## Навчальні сесії та календар

| Метод | Endpoint | Призначення |
|---|---|---|
| `GET` | `/api/v1/sessions/` | Пагінований список власних сесій; фільтри `start`, `end`, `task`, `status` |
| `POST` | `/api/v1/sessions/` | Створення ручної сесії |
| `GET` | `/api/v1/sessions/{id}/` | Перегляд деталей сесії |
| `PATCH` | `/api/v1/sessions/{id}/` | Редагування ручної сесії або перенесення сесії активного плану |
| `DELETE` | `/api/v1/sessions/{id}/` | М'яке видалення: скасування сесії зі збереженням історії |
| `POST` | `/api/v1/sessions/{id}/complete/` | Завершення активної сесії та запис фактичного часу |
| `POST` | `/api/v1/sessions/{id}/cancel/` | Скасування активної сесії |
| `GET` | `/api/calendar/events/?start=…&end=…` | Події календаря в межах timezone-aware періоду |

Створення приймає `task`, timezone-aware `start_at`, `end_at` та необов'язкові `notes`. Створена вручну сесія отримує `source=manual` і не належить плану. Сесії активного плану мають `source=optimizer`; їх можна переносити й змінювати тривалість, але не можна переприв'язати до іншого завдання або плану. Зміни відхиляються для завершених, скасованих, чернеткових та архівних сесій.

Для ручного створення та перенесення Backend перевіряє timezone-aware межі, кратність тривалості 30 хвилинам, вирівнювання початку/кінця на 00/30 хвилин, максимальну тривалість сесії, денне навантаження, перерви, доступність користувача та перетини. Помилки полів повертають `400`, а конфлікт із наявною сесією — `409`. Пов'язані завдання та сесії завжди обмежені поточним користувачем. Для уникнення одночасних конфліктів запис серіалізується блокуванням рядка власника.

Позначення виконання приймає фактичну тривалість; вона не змінює `Task.estimated_remaining_minutes`:

```http
POST /api/v1/sessions/103/complete/
Authorization: Bearer <access-token>
Content-Type: application/json
```

```json
{ "actual_duration_minutes": 50 }
```

`DELETE` і `/cancel/` ставлять `status=cancelled`, а не видаляють запис. Завершувати можна лише сесію, прив'язану до активного плану, або ручну сесію; планові сесії неактивного стану не можна завершити. Скасовані сесії зберігаються в історії, але не показуються календарем.

Календарний endpoint вимагає обидва параметри `start` і `end` у ISO 8601 з часовим поясом. `end` є виключною межею; період не може перевищувати 93 дні. Відповідь — масив подій у форматі FullCalendar:

```json
[
  {
    "id": "103",
    "title": "Лабораторний звіт",
    "start": "2026-12-11T09:00:00+02:00",
    "end": "2026-12-11T10:00:00+02:00",
    "backgroundColor": "#214f86",
    "borderColor": "#214f86",
    "textColor": "#ffffff",
    "extendedProps": {
      "session_id": 103,
      "task_id": 8,
      "subject_name": "Фізика",
      "status": "planned",
      "source": "optimizer",
      "plan_id": 42,
      "duration_minutes": 60,
      "actual_duration_minutes": null,
      "notes": ""
    }
  }
]
```

Календар повертає лише ручні сесії без плану та сесії активного плану; чернетки, архівні плани й скасовані сесії виключені. Усі значення datetime залишаються timezone-aware; Frontend відображає їх у часовому поясі профілю.

## Аналітика

| Метод | Endpoint | Призначення |
|---|---|---|
| `GET` | `/api/v1/analytics/dashboard/` | Агрегати Dashboard: завдання, дедлайни, сьогоднішні сесії та навантаження тижня |
| `GET` | `/api/v1/analytics/activity/?days=7\|30\|90` | Статистика завдань, щоденна/тижнева активність, предмети й ефективність планування |

`GET /api/v1/analytics/dashboard/` вимагає автентифікації та повертає всі показники одним агрегованим запитом. `task_stats.total` рахує завдання, крім архівних; `completed`, `in_progress` і `new` розбиті за статусами, а `overdue` є частиною активних завдань із минулим дедлайном. `completion_percent` рахується від неархівних завдань. `upcoming_deadlines` містить до п'яти найближчих активних завдань із дедлайном, включно з простроченими.

`today_sessions` включає ручні сесії й сесії активного плану за поточний локальний день, виключає чернетки, архівні плани та скасовані сесії. Завершені сесії цього дня зберігаються у відповіді для відображення статусу. `weekly_load` містить усі сім днів від понеділка до неділі в часовому поясі профілю; сума `weekly_planned_minutes` рахує лише заплановані та поточні сесії видимого календаря, без завершених. Усі агрегати обмежені поточним користувачем.

`GET /api/v1/analytics/activity/?days=30` приймає тільки `7`, `30` або `90`. Період обчислюється за локальним часовим поясом профілю й включає поточну дату. Відповідь містить `task_stats`, `daily_activity`, `weekly_activity`, `subject_distribution` та `planning_efficiency`. Скасовані сесії й сесії чернеток не враховуються. Плановий час рахується з інтервалу початку/завершення; фактичний — тільки з `actual_duration_minutes` завершених сесій. Активовані раніше плани залишаються в історичному аналізі після архівації. `difference_minutes` — фактичний час мінус запланований.

Приклад скороченої відповіді:

```json
{
  "timezone": "Europe/Kyiv",
  "period_days": 30,
  "start_date": "2026-11-11",
  "end_date": "2026-12-10",
  "task_stats": {"total": 8, "completed": 2, "active": 5, "overdue": 1, "completion_percent": 25.0},
  "daily_activity": [{"date": "2026-12-10", "planned_minutes": 60, "actual_minutes": 45, "completed_sessions": 1}],
  "weekly_activity": [{"week_start": "2026-12-07", "planned_minutes": 240, "actual_minutes": 180, "completed_sessions": 4}],
  "subject_distribution": [{"subject_id": 4, "subject_name": "Фізика", "color": "#3659A2", "planned_minutes": 120, "actual_minutes": 90, "planned_share_percent": 50.0, "actual_share_percent": 45.0}],
  "planning_efficiency": {"planned_minutes": 240, "actual_minutes": 180, "difference_minutes": -60, "completed_planned_sessions": 3}
}
```

Часткове оновлення `/api/v1/auth/me/` також приймає `default_priority_weight` і `default_urgency_weight` (десяткові значення від 0 до 1, до трьох знаків після коми); Backend перевіряє суму 1. Поточний пароль для остаточного видалення потрібен у `DELETE /api/v1/auth/delete-account/`:

```json
{ "password": "<поточний пароль>" }
```

Endpoint видаляє акаунт і всі його записи транзакційно та повертає `204` після успіху. Неправильний пароль повертає `400`; анонімний запит — `401`.

Приклад скороченої відповіді:

```json
{
  "timezone": "Europe/Kyiv",
  "today": "2026-12-10",
  "week": { "start_date": "2026-12-07", "end_date": "2026-12-13" },
  "task_stats": {
    "total": 8,
    "completed": 2,
    "in_progress": 3,
    "new": 3,
    "overdue": 1,
    "completion_percent": 25.0
  },
  "upcoming_deadlines": [
    {
      "id": 12,
      "title": "Лабораторний звіт",
      "subject_name": "Фізика",
      "subject_color": "#3659A2",
      "priority": 5,
      "deadline": "2026-12-11T18:00:00+02:00",
      "status": "in_progress",
      "is_overdue": false
    }
  ],
  "today_sessions": [],
  "weekly_load": [
    { "date": "2026-12-07", "planned_minutes": 90, "session_count": 2 }
  ],
  "weekly_planned_minutes": 90
}
```

## Адміністративний API

Усі маршрути мають префікс `/api/admin/`. Запити вимагають чинний Bearer access token та `is_active=True`. Звичайний користувач отримує `403`; staff-адміністратор має мати зазначений permission, а суперкористувач проходить усі перевірки.

| Метод | Endpoint | Permission | Призначення |
|---|---|---|---|
| `GET` | `/api/admin/access/` | будь-який admin permission | Поточні ім’я, email, роль і доступні custom permissions для Admin Panel |
| `GET` | `/api/admin/dashboard/?days=7\|30\|90` | `view_admin_dashboard` | Реальні лічильники, реєстрації/накопичувальний приріст, стан акаунтів, використання планів і короткий список подій |
| `GET` | `/api/admin/users/` | `view_users` | Пошук, фільтрація, сортування та серверна пагінація користувачів |
| `GET` | `/api/admin/users/{id}/` | `view_users` | Публічні для адміністратора поля акаунта та його роль |
| `PATCH` | `/api/admin/users/{id}/` | `manage_users` | Зміна `email`, `first_name`, `last_name`, необов’язкова причина; не приймає роль чи пароль |
| `GET` | `/api/admin/users/{id}/activity/` | `view_users` | Агрегати предметів, завдань, планів і сесій без текстів приватного вмісту |
| `POST` | `/api/admin/users/{id}/block/` | `block_users` | Встановлює `is_active=false`, відкликає refresh-токени та збільшує версію токенів; причина обов’язкова |
| `POST` | `/api/admin/users/{id}/unblock/` | `block_users` | Встановлює `is_active=true`; попередні причини залишаються в журналі |
| `DELETE` | `/api/admin/users/{id}/` | `delete_users` | Остаточне видалення після підтвердження email та причини; повертає `204` |
| `POST` | `/api/admin/users/{id}/role/` | лише суперкористувач + `manage_admin_roles` | Призначає `user`, `admin` або `superuser` та список дозволів |
| `GET` | `/api/admin/audit-log/` | `view_audit_logs` | Незмінний історичний журнал адміністративних дій |

Список користувачів приймає `page`, `page_size` (максимум 100), `search` (email, ім’я, прізвище або числовий ID), `status=all|active|blocked`, `role=all|user|admin|superuser`, `date_from`, `date_to` та `ordering=date_joined|-date_joined|last_login|-last_login|email|-email|first_name|-first_name`. Відповідь стандартна DRF pagination: `count`, `next`, `previous`, `results`.

Дашборд `days` приймає лише 7, 30 або 90. `stats` має `total`, `active`, `blocked`, `administrators`, `new_registrations_7_days`, `subjects`, `tasks`, `plans`; `registrations` містить денні `registrations` і `cumulative_users`; `plan_usage` — `created_plans` та `activated_plans`. Показники обчислюються з PostgreSQL. Короткі `recent_actions` не містять JSON details; повний журнал захищений окремим permission.

Фільтри журналу: `page`, `page_size`, `action`, `actor_id`, `target_user_id`, `search` (email цільового акаунта), `date_from`, `date_to`. Доступні `action`: `USER_CREATED`, `USER_BLOCKED`, `USER_UNBLOCKED`, `USER_UPDATED`, `USER_DELETED`, `USER_ROLE_CHANGED`.

Приклади:

```http
GET /api/admin/users/?search=anna&page=1&page_size=20&status=active&ordering=-date_joined
Authorization: Bearer <access-token>
```

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [{"id": 27, "email": "anna@example.test", "first_name": "Анна", "last_name": "Коваль", "date_joined": "2026-12-01T10:00:00Z", "last_login": null, "is_active": true, "role": "user"}]
}
```

```http
POST /api/admin/users/27/block/
Authorization: Bearer <access-token>
Content-Type: application/json

{"reason":"Порушення правил сервісу"}
```

Блокування або розблокування повертає профіль адміністративного списку. Некоректні дані повертають `400`, недостатні права — `403`, невідповідність стану/заборона захисного правила — `409`. Блокування заборонене для самого адміністратора; звичайний staff не може керувати суперкористувачем. Після блокування старий access token відхиляється при кожному запиті, а refresh token вноситься до blacklist. Після розблокування потрібен новий вхід.

```http
DELETE /api/admin/users/27/
Authorization: Bearer <access-token>
Content-Type: application/json

{"confirmation_email":"anna@example.test","reason":"Запит користувача"}
```

Перед видаленням audit snapshot створюється в тій самій транзакції; навчальні персональні записи остаточно видаляються визначеним сервісом видалення акаунта. Не можна видалити себе, а суперкористувач захищає власний останній доступ.

```http
POST /api/admin/users/27/role/
Authorization: Bearer <superuser-access-token>
Content-Type: application/json

{"role":"admin","permissions":["view_users","block_users"],"reason":"Черговий адміністратор"}
```

```json
{"id":27,"email":"anna@example.test","role":"admin","is_staff":true,"is_superuser":false,"permissions":["view_users","block_users"]}
```

`GET /api/admin/users/{id}/activity/` повертає лише лічильники `subject_count`, `task_count`, `completed_task_count`, `plan_count`, `session_count`, `actual_study_minutes`; назви завдань, описи й нотатки не повертаються.

`GET /api/admin/audit-log/?action=USER_BLOCKED&actor_id=3&search=anna&date_from=2026-12-01&date_to=2026-12-10&page=1&page_size=25` повертає сторінковий список із полями actor/target snapshots, action, reason, details і `created_at`. Записів не можна створити, відредагувати чи видалити через Admin API.

Custom permissions Django визначені в `accounts.User`: `view_admin_dashboard`, `view_users`, `manage_users`, `block_users`, `delete_users`, `view_audit_logs`, `manage_admin_roles`. Лише суперкористувач може змінювати роль та список permissions через React endpoint; звичайна реєстрація та профіль не можуть змінити `is_staff`, `is_superuser` або permissions. Django Admin залишається доступним за `/admin/` і доповнює React Admin Panel.

## Загальні правила контракту

- Усі приватні endpoints вимагають автентифікації. CSRF endpoint відкритий, cookie endpoints автентифікації захищені CSRF.
- Усі операції з приватними об'єктами обмежуються поточним користувачем; підміна ID не дає доступу до чужих записів.
- Пов'язані ID перевіряються на того самого власника.
- Списки мають підтримувати пагінацію; параметри дат передаються в узгодженому ISO 8601 форматі з timezone.
- Використовуй стандартні статуси: `400` для помилок валідації, `401` для відсутньої/невалідної автентифікації, `403` для забороненої операції, `404` для недоступного ресурсу, `409` для конфлікту стану/часу.
- Помилки мають мати послідовну JSON-структуру з коротким повідомленням і, для валідації, переліком полів. Не повертай секрети чи внутрішні stack traces.
- У разі зміни endpoint або форми відповіді оновлюй цей документ та відповідні типи й запити Frontend.
