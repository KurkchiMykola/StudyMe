"""Create a repeatable, realistic StudyMe demo account and study data."""

from __future__ import annotations

import getpass
import os
import sys
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException

from apps.accounts.models import UserProfile
from apps.availability.models import AvailabilityException, AvailabilityRule
from apps.availability.services import get_user_available_intervals
from apps.planning.models import StudyPlan, StudySession
from apps.planning.services import build_optimization_context, create_optimized_plan, delete_draft_plan
from apps.planning.session_services import create_manual_session, update_study_session
from apps.subjects.models import Subject
from apps.tasks.models import Task


DEFAULT_EMAIL = "demo@studyflow.local"
DEMO_PLAN_KEY = "studyme-seed-demo-v1"
EXCEPTION_PREFIX = "StudyMe seed demo:"
SESSION_PREFIX = "StudyMe seed demo:"

SUBJECTS = (
    ("programming", "Програмування", "#3659A2", "Основи програмування та алгоритми."),
    ("math", "Математика", "#7C3AED", "Математичні дисципліни й розрахунки."),
    ("graphics", "Комп'ютерна графіка", "#0891B2", "Моделювання, матеріали та візуалізація."),
    ("english", "Англійська мова", "#059669", "Лексика, читання й академічне письмо."),
    ("databases", "Бази даних", "#D97706", "Проєктування схем, SQL та індекси."),
    ("networks", "Комп'ютерні мережі", "#DB2777", "Мережеві протоколи, адресація й діагностика."),
)

TASKS = (
    ("library_project", "Завершений проєкт: каталог книг", "programming", 30, 4, -3, Task.Status.COMPLETED),
    ("math_test", "Підготовка до контрольної: похідні", "math", 120, 5, 2, Task.Status.IN_PROGRESS),
    ("graphics_lab", "Лабораторна: 3D-моделювання", "graphics", 90, 4, 3, Task.Status.NEW),
    ("english_essay", "Есе про цифрові технології", "english", 120, 3, 5, Task.Status.IN_PROGRESS),
    ("database_schema", "Нормалізація схеми інтернет-магазину", "databases", 180, 5, 6, Task.Status.NEW),
    ("subnetting", "Практика: підмережі та CIDR", "networks", 90, 4, 8, Task.Status.NEW),
    ("search_algorithms", "Порівняння алгоритмів пошуку", "programming", 150, 4, 9, Task.Status.NEW),
    ("integrals", "Набір вправ на інтеграли", "math", 120, 2, 10, Task.Status.NEW),
    ("materials", "Матеріали й освітлення сцени", "graphics", 180, 3, 12, Task.Status.NEW),
    ("vocabulary", "Словник академічної англійської", "english", 60, 2, 13, Task.Status.NEW),
    ("transactions", "Транзакції та індекси SQL", "databases", 120, 3, 14, Task.Status.NEW),
    ("osi_report", "Короткий звіт про модель OSI", "networks", 90, 4, 15, Task.Status.NEW),
    ("recursion", "Повторення рекурсії", "programming", 60, 2, None, Task.Status.NEW),
    ("overdue_graphs", "Прострочене завдання: графи", "programming", 60, 5, -1, Task.Status.IN_PROGRESS),
    ("math_review", "Завершений конспект з алгебри", "math", 30, 3, -5, Task.Status.COMPLETED),
)

WEEKLY_RULES = (
    (AvailabilityRule.Weekday.MONDAY, time(16), time(18)),
    (AvailabilityRule.Weekday.MONDAY, time(19), time(21)),
    (AvailabilityRule.Weekday.TUESDAY, time(17), time(20)),
    (AvailabilityRule.Weekday.WEDNESDAY, time(16), time(19)),
    (AvailabilityRule.Weekday.THURSDAY, time(17), time(20)),
    (AvailabilityRule.Weekday.FRIDAY, time(15), time(18)),
    (AvailabilityRule.Weekday.SATURDAY, time(10), time(14)),
)


class Command(BaseCommand):
    help = "Створює демонстраційного користувача та ідемпотентний набір навчальних даних."

    def add_arguments(self, parser):
        parser.add_argument("--email", default=DEFAULT_EMAIL, help=f"Email демо-користувача (типово: {DEFAULT_EMAIL}).")
        parser.add_argument("--password", help="Пароль для нового демо-користувача. Якщо не заданий, буде запитано приховано.")

    def handle(self, *args, **options):
        User = get_user_model()
        email = User.objects.normalize_email(options["email"].strip()).lower()
        existing = User._base_manager.filter(email__iexact=email).first()

        if existing and (existing.is_staff or existing.is_superuser):
            raise CommandError("Для демонстраційних даних потрібен звичайний користувач, а не адміністратор.")
        if existing and not existing.is_active:
            raise CommandError("Демо-користувач заблокований. Розблокуйте його окремо перед повторним запуском.")
        if existing and StudyPlan.objects.filter(user=existing, status=StudyPlan.Status.ACTIVE).exists():
            self.stdout.write(
                self.style.WARNING(
                    "Користувач уже має активний план. Демо-дані залишено без змін, щоб не порушити його розклад."
                )
            )
            return

        password = options.get("password") or os.environ.get("STUDYME_DEMO_PASSWORD")
        needs_password = existing is None or (existing is not None and not existing.has_usable_password())
        if needs_password:
            password = password or self._prompt_for_password()
            self._validate_password(password, User(email=email))

        with transaction.atomic():
            if existing is None:
                user = User.objects.create_user(
                    email=email,
                    password=password,
                    first_name="Демо",
                    last_name="Користувач",
                )
            else:
                user = existing
                if not user.has_usable_password():
                    user.set_password(password)
                    user.save(update_fields=("password",))

            profile, _ = UserProfile.objects.get_or_create(
                user=user,
                defaults={
                    "timezone": "Europe/Kyiv",
                    "max_daily_minutes": 240,
                    "max_session_minutes": 90,
                },
            )
            local_timezone = ZoneInfo(profile.timezone)
            local_today = timezone.now().astimezone(local_timezone).date()

            subjects = self._seed_subjects(user)
            tasks = self._seed_tasks(user, subjects, local_today, local_timezone)
            self._seed_availability(user, local_today)
            completed_count = self._seed_completed_sessions(user, tasks, local_today, local_timezone)
            manual_session = self._seed_future_manual_session(
                user, profile, tasks["subnetting"], local_today, local_timezone
            )
            plan, plan_created = self._seed_optimization_plan(user, profile, local_today)

        self.stdout.write(self.style.SUCCESS(f"Демо-користувач готовий: {user.email}"))
        self.stdout.write(f"Предметів: {len(subjects)}; завдань: {len(tasks)}; завершених демо-сесій: {completed_count}.")
        if manual_session:
            self.stdout.write(
                f"Ручна демо-сесія ({manual_session.get_status_display()}): {manual_session.start_at.isoformat()}."
            )
        else:
            self.stdout.write(self.style.WARNING("Не вдалося знайти вільний слот для ручної демо-сесії."))
        if plan_created:
            self.stdout.write(
                f"Створено чернетку оптимізатора #{plan.pk} зі статусом «{plan.optimizer_status}»; активний план не змінено."
            )
        else:
            self.stdout.write(f"Чернетка оптимізації #{plan.pk} уже існує; повторний запуск не створив її дубль.")

    def _prompt_for_password(self) -> str:
        if not sys.stdin.isatty():
            raise CommandError(
                "Для нового демо-користувача передайте --password або встановіть STUDYME_DEMO_PASSWORD."
            )
        try:
            password = getpass.getpass("Пароль демо-користувача (введення приховане): ")
            confirmation = getpass.getpass("Повторіть пароль: ")
        except (EOFError, OSError) as exc:
            raise CommandError("Не вдалося безпечно прочитати пароль. Передайте його через --password.") from exc
        if not password or password != confirmation:
            raise CommandError("Паролі порожні або не збігаються.")
        return password

    @staticmethod
    def _validate_password(password: str, user) -> None:
        try:
            validate_password(password, user=user)
        except ValidationError as exc:
            raise CommandError("Пароль не пройшов перевірку: " + " ".join(exc.messages)) from exc

    @staticmethod
    def _seed_subjects(user) -> dict[str, Subject]:
        result = {}
        for key, name, color, description in SUBJECTS:
            subject, _ = Subject.objects.update_or_create(
                user=user,
                name=name,
                defaults={
                    "color": color,
                    "description": description,
                    "teacher": "Демонстраційний викладач",
                },
            )
            result[key] = subject
        return result

    @staticmethod
    def _seed_tasks(user, subjects, local_today: date, local_timezone: ZoneInfo) -> dict[str, Task]:
        result = {}
        for key, title, subject_key, remaining, priority, deadline_days, status in TASKS:
            deadline = None
            if deadline_days is not None:
                local_deadline = datetime.combine(
                    local_today + timedelta(days=deadline_days), time(23, 30), tzinfo=local_timezone
                )
                deadline = local_deadline
            task = Task.objects.filter(user=user, title=title).order_by("id").first()
            values = {
                "subject": subjects[subject_key],
                "description": f"Демонстраційне завдання з розділу «{subjects[subject_key].name}».",
                "estimated_remaining_minutes": remaining,
                "priority": priority,
                "deadline": deadline,
                "status": status,
            }
            if task is None:
                task = Task.objects.create(user=user, title=title, **values)
            else:
                changed = False
                for field, value in values.items():
                    if getattr(task, field) != value:
                        setattr(task, field, value)
                        changed = True
                if changed:
                    task.save()
            result[key] = task
        return result

    @staticmethod
    def _seed_availability(user, local_today: date) -> None:
        for weekday, start_time, end_time in WEEKLY_RULES:
            rule, _ = AvailabilityRule.objects.get_or_create(
                user=user,
                weekday=weekday,
                start_time=start_time,
                defaults={"end_time": end_time, "is_active": True},
            )
            if rule.end_time != end_time or not rule.is_active:
                rule.end_time = end_time
                rule.is_active = True
                rule.save()

        # Exceptions owned by this command are refreshed so the moving dates
        # stay useful while unrelated user-created exceptions remain intact.
        AvailabilityException.objects.filter(user=user, description__startswith=EXCEPTION_PREFIX).delete()
        exceptions = (
            (2, time(10), time(12), AvailabilityException.Type.REPLACE, False, "Замінений графік на цю дату"),
            (1, time(17), time(17, 30), AvailabilityException.Type.BLOCK, False, "Перерва в доступності"),
            (4, time(19), time(20), AvailabilityException.Type.ADD, False, "Додаткове вікно для навчання"),
            (6, time.min, time.max, AvailabilityException.Type.BLOCK, True, "Повністю недоступний день"),
        )
        for day_offset, start_time, end_time, exception_type, is_all_day, label in exceptions:
            AvailabilityException.objects.create(
                user=user,
                date=local_today + timedelta(days=day_offset),
                start_time=start_time,
                end_time=end_time,
                type=exception_type,
                is_all_day=is_all_day,
                description=f"{EXCEPTION_PREFIX} {label}",
            )

    @staticmethod
    def _seed_completed_sessions(user, tasks, local_today: date, local_timezone: ZoneInfo) -> int:
        samples = (
            ("completed-library", "library_project", 3, time(16), 55),
            ("completed-math", "math_review", 2, time(17), 70),
        )
        for key, task_key, day_offset, start_time, actual_minutes in samples:
            start_at = datetime.combine(local_today - timedelta(days=day_offset), start_time, tzinfo=local_timezone)
            marker = f"{SESSION_PREFIX} {key}"
            session = StudySession.objects.filter(user=user, notes=marker).order_by("id").first()
            values = {
                "task": tasks[task_key],
                "plan": None,
                "start_at": start_at,
                "end_at": start_at + timedelta(minutes=60),
                "actual_duration_minutes": actual_minutes,
                "status": StudySession.Status.COMPLETED,
                "source": StudySession.Source.MANUAL,
                "notes": marker,
            }
            if session is None:
                StudySession.objects.create(user=user, **values)
            else:
                changed = False
                for field, value in values.items():
                    if getattr(session, field) != value:
                        setattr(session, field, value)
                        changed = True
                if changed:
                    session.save()
        return len(samples)

    @staticmethod
    def _seed_future_manual_session(user, profile, task, local_today: date, local_timezone: ZoneInfo):
        marker = f"{SESSION_PREFIX} manual-calendar-session"
        existing = StudySession.objects.filter(user=user, notes=marker).order_by("id").first()
        # Once the sample event exists, respect any later user move, completion
        # or cancellation instead of rewriting their calendar on a seed rerun.
        if existing:
            return existing

        duration_minutes = min(60, profile.max_session_minutes, profile.max_daily_minutes)
        duration_minutes -= duration_minutes % 30
        if duration_minutes < 30:
            return None

        search_end = local_today + timedelta(days=14)
        intervals = get_user_available_intervals(user, local_today, search_end)
        now = timezone.now().astimezone(local_timezone)
        for interval in intervals:
            start = max(interval.start_at.astimezone(local_timezone), now + timedelta(minutes=1))
            minute_of_day = start.hour * 60 + start.minute
            minute_of_day = ((minute_of_day + 29) // 30) * 30
            if minute_of_day >= 1440:
                continue
            candidate = datetime.combine(
                start.date(),
                time(minute_of_day // 60, minute_of_day % 60),
                tzinfo=local_timezone,
            )
            if candidate < start:
                candidate += timedelta(minutes=30)
            while candidate + timedelta(minutes=duration_minutes) <= interval.end_at.astimezone(local_timezone):
                end_at = candidate + timedelta(minutes=duration_minutes)
                try:
                    if existing:
                        session = update_study_session(
                            user,
                            existing.pk,
                            {"start_at": candidate, "end_at": end_at, "notes": marker},
                        )
                    else:
                        session = create_manual_session(
                            user,
                            {"task": task, "start_at": candidate, "end_at": end_at, "notes": marker},
                        )
                    return session
                except APIException:
                    # Keep scanning available slots after a normal scheduling
                    # conflict; unexpected programming/database errors surface.
                    pass
                candidate += timedelta(minutes=30)
        return None

    @staticmethod
    def _seed_optimization_plan(user, profile, local_today: date):
        existing = StudyPlan.objects.filter(user=user, calculation_summary___demo_seed_key=DEMO_PLAN_KEY).first()
        settings = {
            "alpha": float(profile.default_priority_weight),
            "beta": float(profile.default_urgency_weight),
            "time_limit_seconds": 10.0,
            "max_daily_minutes": profile.max_daily_minutes,
            "max_session_minutes": profile.max_session_minutes,
        }
        end_date = local_today + timedelta(days=13)
        if existing:
            if existing.status != StudyPlan.Status.DRAFT:
                # The owner may have activated or archived the seed plan; do
                # not replace a plan they have already acted on.
                return existing, False
            if existing.start_date == local_today and existing.end_date == end_date:
                _, current_fingerprint, _ = build_optimization_context(
                    user.pk, local_today, end_date, settings
                )
                if current_fingerprint == existing.calculation_summary.get("_input_fingerprint"):
                    return existing, False
            # Only replace an unchanged-state demo draft through the existing
            # guarded service. Active plans and user-created drafts are untouched.
            delete_draft_plan(user, existing.pk)

        plan = create_optimized_plan(user, start_date=local_today, end_date=end_date, settings=settings)
        summary = dict(plan.calculation_summary)
        summary["_demo_seed_key"] = DEMO_PLAN_KEY
        StudyPlan.objects.filter(pk=plan.pk).update(calculation_summary=summary)
        plan.calculation_summary = summary
        return plan, True
