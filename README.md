# StudyMe

StudyMe is a full-stack study-planning application. The repository includes a Django REST API, PostgreSQL connectivity, cookie-protected JWT authentication, account/profile management, owner-scoped subject/task CRUD, an isolated PuLP optimizer, study-plan lifecycle APIs, and a responsive React application with calendar and optimization pages.

## Stack

- Backend: Python 3.13, Django 5.2, Django REST Framework, Simple JWT, django-cors-headers, django-environ, psycopg.
- Database: local PostgreSQL service.
- Frontend: React, TypeScript, Vite, Tailwind CSS 4, React Router, TanStack Query, Axios, React Hook Form, Zod, Lucide React.
- Docker is not required or used by the local setup.

## Project layout

```text
backend/
  config/                 # Standard Django project scaffold and project settings
  apps/
    accounts/             # Email-based user, profile, JWT authentication, and Django Admin
    common/               # Public API health check
    subjects/             # Subject model
    tasks/                # Task model and derived actual-time total
    availability/         # Weekly rules and dated exceptions
    planning/              # StudyPlan and StudySession models
    analytics/             # Empty app scaffold for a later stage
frontend/
  src/api/                # Shared Axios client with in-memory access-token refresh
  src/components/layout/  # App layout, Sidebar, Header
  src/features/auth/      # Registration, login, session management, route guards
  src/features/subjects/  # Subject API, TanStack Query, forms and validation
  src/features/tasks/     # Task API, TanStack Query, forms and validation
  src/features/health/    # React-to-Django connectivity check
docs/                     # Architecture, database, API, roadmap
```

## Environment setup

Copy the example file from the repository root and use your local PostgreSQL credentials in `.env`:

```powershell
Copy-Item .env.example .env
```

The host, port, and PostgreSQL user match the referenced settings: `127.0.0.1:5432`, user `postgres`. That server's existing `database` database already contains another Django project's migration history and tables, so StudyMe uses a separate `studyme` database on the same PostgreSQL service. This keeps the existing data untouched. The local `.env` is ignored by Git and holds the password; do not commit it.

If the `studyme` database does not exist on a new machine, create it once from PowerShell (with PostgreSQL command-line tools available):

```powershell
createdb -U postgres -h 127.0.0.1 -p 5432 studyme
```

The current development workspace includes an ignored Python runtime at `backend/.runtime/python`. For this checkout, use the commands in the next section. On a new machine with Python 3.13 installed, create a virtual environment and install dependencies with the standard commands:

```powershell
Set-Location .\backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run Backend (PowerShell)

Open PowerShell at the repository root. Start the existing PostgreSQL Windows service first, then run:

```powershell
Set-Location .\backend
.\.runtime\python\python.exe manage.py check
.\.runtime\python\python.exe manage.py migrate
.\.runtime\python\python.exe manage.py createsuperuser
.\.runtime\python\python.exe manage.py runserver 127.0.0.1:8000
```

These are Django's standard `manage.py` commands; the generated `manage.py` is kept as generated. If using the virtual environment on another machine, activate it and use the standard `python manage.py ...` commands.

The Admin is at `http://127.0.0.1:8000/admin/`. Health-check: `GET http://127.0.0.1:8000/api/health/`. It returns HTTP 200 when Django and PostgreSQL respond, or HTTP 503 when the database is unavailable.

Authentication API:

- `GET /api/v1/auth/csrf/` — initialize the CSRF cookie/token used for cookie-backed requests.
- `POST /api/v1/auth/register/` and `POST /api/v1/auth/login/` — create an account or sign in. The response includes a short-lived access token and user profile; the refresh token is only set as an HttpOnly cookie.
- `POST /api/v1/auth/refresh/` — rotate the refresh cookie and return a new access token.
- `POST /api/v1/auth/logout/` — blacklist the refresh token and clear its cookie.
- `GET/PATCH /api/v1/auth/me/` — read or update the signed-in user's name and profile settings.
- `POST /api/v1/auth/change-password/` — validate and change the password, then require a new sign-in.

Cookie-backed requests include credentials and the `X-CSRFToken` received from the CSRF endpoint. In local development, Vite proxies `/api` to Django so the browser uses same-origin cookies on either `localhost` or `127.0.0.1`.

## Run Frontend (PowerShell)

Open a second PowerShell window at the repository root:

```powershell
Set-Location .\frontend
npm install
npm run dev
```

Open `http://localhost:5173/login` to sign in or `/register` to create an account. Successful registration signs in and opens `/dashboard`; `/profile` edits account settings and password. The `/api-check` page calls Django and displays the PostgreSQL connection state. Vite proxies `/api` to Django; `VITE_API_BASE_URL` can override the default for another environment.

## Checks

Backend, from the repository root:

```powershell
Set-Location .\backend
.\.runtime\python\python.exe manage.py check
.\.runtime\python\python.exe manage.py test
```

Frontend, from the repository root:

```powershell
Set-Location .\frontend
npm test
npm run typecheck
npm run build
```

## Current scope

The project includes PostgreSQL configuration and migrations for the email-based Django user, profile, subjects, tasks, availability rules/exceptions, study plans, and sessions. Admin, account registration and login, JWT refresh rotation, profile/password management, owner-scoped subject/task CRUD, availability management, the isolated PuLP optimizer, transactional plan activation, StudySession APIs, FullCalendar, the API-backed `/optimization` page, and the aggregated `/dashboard` page are implemented. Additional analytics breakdowns remain on the roadmap.
