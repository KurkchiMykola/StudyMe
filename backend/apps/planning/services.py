"""Django adapters and lifecycle services for the pure planning optimizer."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import date, datetime, time, timedelta, timezone as datetime_timezone
from decimal import Decimal
from enum import Enum
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import APIException

from apps.accounts.models import UserProfile
from apps.availability.services import get_user_available_intervals
from apps.planning.models import StudyPlan, StudySession
from apps.planning.optimization import (
    AvailabilityInterval,
    FixedSessionInput,
    OptimizationInput,
    SolverStatus,
    TaskInput,
    optimize,
)
from apps.tasks.models import Task


class PlanConflict(APIException):
    status_code = 409
    default_code = "plan_conflict"
    default_detail = "Дані плану змінилися. Створіть новий план і повторіть дію."


def build_optimization_context(user_id, start_date: date, end_date: date, settings: dict, *, now=None):
    """Build pure-Python optimizer input and a stable source-data fingerprint."""
    user_model = get_user_model()
    user = user_model.objects.select_related("profile").get(pk=user_id)
    profile, _ = UserProfile.objects.get_or_create(user=user)
    user.profile = profile
    local_timezone = ZoneInfo(profile.timezone)
    now = now or timezone.now()

    tasks_qs = Task.objects.filter(user_id=user_id, status__in=(Task.Status.NEW, Task.Status.IN_PROGRESS)).order_by("id")
    task_rows = list(tasks_qs)
    tasks = tuple(
        TaskInput(
            id=task.pk,
            title=task.title,
            remaining_minutes=task.estimated_remaining_minutes,
            priority=task.priority,
            deadline=task.deadline,
            status=task.status,
        )
        for task in task_rows
    )

    resolved_intervals = get_user_available_intervals(user, start_date, end_date)
    intervals = tuple(AvailabilityInterval(item.start_at, item.end_at) for item in resolved_intervals)
    range_start = datetime.combine(start_date, time.min, tzinfo=local_timezone)
    range_end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=local_timezone)

    fixed_qs = StudySession.objects.filter(
        user_id=user_id,
        start_at__lt=range_end,
        end_at__gt=range_start,
    ).exclude(status=StudySession.Status.CANCELLED).filter(
        Q(source=StudySession.Source.MANUAL)
        | Q(source=StudySession.Source.OPTIMIZER, status__in=(StudySession.Status.IN_PROGRESS, StudySession.Status.COMPLETED))
    ).order_by("start_at", "id")
    fixed_rows = list(fixed_qs)
    fixed_sessions = tuple(
        FixedSessionInput(
            start_at=session.start_at,
            end_at=session.end_at,
            status=session.status,
            source=session.source,
        )
        for session in fixed_rows
    )

    optimizer_input = OptimizationInput(
        tasks=tasks,
        timezone=profile.timezone,
        available_intervals=intervals,
        start_date=start_date,
        end_date=end_date,
        max_daily_minutes=settings.get("max_daily_minutes", profile.max_daily_minutes),
        max_session_minutes=settings.get("max_session_minutes", profile.max_session_minutes),
        fixed_sessions=fixed_sessions,
        alpha=settings["alpha"],
        beta=settings["beta"],
        now=now,
        time_limit_seconds=settings["time_limit_seconds"],
    )
    fingerprint = _input_fingerprint(
        user_id,
        start_date,
        end_date,
        settings,
        profile,
        task_rows,
        resolved_intervals,
        fixed_rows,
    )
    return optimizer_input, fingerprint, {task.pk: task for task in task_rows}


def create_optimized_plan(user, *, start_date: date, end_date: date, settings: dict) -> StudyPlan:
    request, initial_fingerprint, _ = build_optimization_context(user.pk, start_date, end_date, settings)
    result = optimize(request)
    accepted = result.solver_status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    optimizer_status = (
        StudyPlan.OptimizerStatus.SUCCEEDED
        if accepted
        else StudyPlan.OptimizerStatus.INFEASIBLE
        if result.solver_status == SolverStatus.INFEASIBLE
        else StudyPlan.OptimizerStatus.FAILED
    )

    summary = _json_normalize(_result_summary(result))
    summary["_input_fingerprint"] = initial_fingerprint
    summary["_generated_sessions_fingerprint"] = _sessions_digest(
        [
            {
                "task_id": session.task_id,
                "start_at": session.start_at,
                "end_at": session.end_at,
                "status": StudySession.Status.PLANNED,
                "source": StudySession.Source.OPTIMIZER,
                "notes": "",
                "actual_duration_minutes": None,
            }
            for session in result.sessions
        ]
        if accepted
        else []
    )

    with transaction.atomic():
        user_model = get_user_model()
        user_model.objects.select_for_update().get(pk=user.pk)
        UserProfile.objects.select_for_update().get(user_id=user.pk)
        _, current_fingerprint, task_map = build_optimization_context(
            user.pk, start_date, end_date, settings
        )
        if current_fingerprint != initial_fingerprint:
            raise PlanConflict("Поки працював оптимізатор, дані завдань, графіка чи сесій змінилися. Запустіть розрахунок ще раз.")
        if accepted and any(session.start_at <= timezone.now() for session in result.sessions):
            raise PlanConflict("Період плану застарів під час розрахунку. Запустіть його ще раз.")

        plan = StudyPlan.objects.create(
            user_id=user.pk,
            start_date=start_date,
            end_date=end_date,
            status=StudyPlan.Status.DRAFT,
            optimizer_status=optimizer_status,
            objective_value=(
                Decimal(str(result.objective_value)).quantize(Decimal("0.000001"))
                if result.objective_value is not None
                else None
            ),
            optimization_settings=dict(settings),
            calculation_summary=summary,
        )
        if accepted:
            for generated in result.sessions:
                task = task_map.get(int(generated.task_id))
                if task is None:
                    raise PlanConflict("Одне із завдань було видалено під час розрахунку.")
                StudySession.objects.create(
                    user_id=user.pk,
                    task=task,
                    plan=plan,
                    start_at=generated.start_at,
                    end_at=generated.end_at,
                    status=StudySession.Status.PLANNED,
                    source=StudySession.Source.OPTIMIZER,
                )
    return plan


def activate_study_plan(user, plan_id) -> StudyPlan:
    """Activate a fresh draft atomically, retaining the old plan on failure."""
    user_model = get_user_model()
    with transaction.atomic():
        user_model.objects.select_for_update().get(pk=user.pk)
        UserProfile.objects.select_for_update().get(user_id=user.pk)
        plan = _get_owned_plan_for_update(plan_id, user.pk)
        if plan.status != StudyPlan.Status.DRAFT:
            raise PlanConflict("Активувати можна лише чернетку плану.")
        if plan.optimizer_status != StudyPlan.OptimizerStatus.SUCCEEDED:
            raise PlanConflict("План не має допустимого результату оптимізатора.")

        sessions = list(plan.sessions.select_for_update().select_related("task").order_by("start_at", "id"))
        if _sessions_digest(sessions) != plan.calculation_summary.get("_generated_sessions_fingerprint"):
            raise PlanConflict("Сесії чернетки змінилися після розрахунку. Згенеруйте план повторно.")
        now = timezone.now()
        if any(session.start_at <= now for session in sessions):
            raise PlanConflict("Частина сесій уже почалася. Згенеруйте план на майбутній період.")
        if _has_overlaps(sessions):
            raise PlanConflict("Сесії чернетки перетинаються між собою.")

        manual_sessions = StudySession.objects.select_for_update().filter(
            user_id=user.pk,
            source=StudySession.Source.MANUAL,
        ).exclude(status=StudySession.Status.CANCELLED)
        for session in sessions:
            if manual_sessions.filter(start_at__lt=session.end_at, end_at__gt=session.start_at).exists():
                raise PlanConflict("Сесія плану конфліктує з зафіксованим ручним навчальним часом.")

        settings = plan.optimization_settings
        _, current_fingerprint, _ = build_optimization_context(
            user.pk, plan.start_date, plan.end_date, settings, now=now
        )
        if current_fingerprint != plan.calculation_summary.get("_input_fingerprint"):
            raise PlanConflict("Завдання, доступність, профіль або ручні сесії змінилися. Згенеруйте актуальний план.")

        StudyPlan.objects.filter(user_id=user.pk, status=StudyPlan.Status.ACTIVE).exclude(pk=plan.pk).update(
            status=StudyPlan.Status.ARCHIVED
        )
        plan.status = StudyPlan.Status.ACTIVE
        plan.activated_at = now
        plan.save(update_fields=("status", "activated_at"))
        return plan


def archive_study_plan(user, plan_id) -> StudyPlan:
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)
        plan = _get_owned_plan_for_update(plan_id, user.pk)
        if plan.status == StudyPlan.Status.ARCHIVED:
            return plan
        plan.status = StudyPlan.Status.ARCHIVED
        plan.save(update_fields=("status",))
        return plan


def delete_draft_plan(user, plan_id) -> None:
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)
        plan = _get_owned_plan_for_update(plan_id, user.pk)
        if plan.status != StudyPlan.Status.DRAFT:
            raise PlanConflict("Видалити можна лише чернетку плану.")
        sessions = list(plan.sessions.select_for_update())
        if any(
            session.source != StudySession.Source.OPTIMIZER
            or session.status != StudySession.Status.PLANNED
            or session.actual_duration_minutes is not None
            for session in sessions
        ):
            raise PlanConflict("Чернетка містить сесії, які не можна видалити разом із планом.")
        StudySession.objects.filter(plan=plan, source=StudySession.Source.OPTIMIZER).delete()
        plan.delete()


def _get_owned_plan_for_update(plan_id, user_id):
    try:
        return StudyPlan.objects.select_for_update().get(pk=plan_id, user_id=user_id)
    except StudyPlan.DoesNotExist as exc:
        raise Http404 from exc


def _input_fingerprint(user_id, start_date, end_date, settings, profile, tasks, intervals, sessions) -> str:
    payload = {
        "user_id": user_id,
        "period": [start_date.isoformat(), end_date.isoformat()],
        "settings": settings,
        "profile": {
            "timezone": profile.timezone,
            "max_daily_minutes": profile.max_daily_minutes,
            "max_session_minutes": profile.max_session_minutes,
        },
        "tasks": [
            {
                "id": task.pk,
                "title": task.title,
                "remaining_minutes": task.estimated_remaining_minutes,
                "priority": task.priority,
                "deadline": task.deadline.isoformat() if task.deadline else None,
                "status": task.status,
                "updated_at": task.updated_at.isoformat(),
            }
            for task in tasks
        ],
        "availability": [[item.start_at.isoformat(), item.end_at.isoformat()] for item in intervals],
        "fixed_sessions": [
            {
                "id": session.pk,
                "start_at": session.start_at.isoformat(),
                "end_at": session.end_at.isoformat(),
                "status": session.status,
                "source": session.source,
                "updated_at": session.updated_at.isoformat(),
            }
            for session in sessions
        ],
    }
    return _digest(payload)


def _sessions_digest(sessions) -> str:
    normalized = []
    for session in sessions:
        if isinstance(session, dict):
            data = session
            task_id = data.get("task_id")
            start_at, end_at = data["start_at"], data["end_at"]
            status, source = data["status"], data["source"]
            notes, actual = data.get("notes", ""), data.get("actual_duration_minutes")
        else:
            task_id = session.task_id
            start_at, end_at = session.start_at, session.end_at
            status, source = session.status, session.source
            notes, actual = session.notes, session.actual_duration_minutes
        normalized.append({
            "task_id": task_id,
            "start_at": start_at.astimezone(datetime_timezone.utc).isoformat(),
            "end_at": end_at.astimezone(datetime_timezone.utc).isoformat(),
            "status": status,
            "source": source,
            "notes": notes,
            "actual_duration_minutes": actual,
        })
    return _digest(normalized)


def _digest(value) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _has_overlaps(sessions) -> bool:
    ordered = sorted(sessions, key=lambda item: item.start_at.astimezone(datetime_timezone.utc))
    return any(
        current.start_at.astimezone(datetime_timezone.utc)
        < previous.end_at.astimezone(datetime_timezone.utc)
        for previous, current in zip(ordered, ordered[1:])
    )


def _result_summary(result) -> dict:
    return {
        "solver_status": result.solver_status.value,
        "objective_value": result.objective_value,
        "solver_message": result.solver_message,
        "scheduled_tasks": [asdict(item) for item in result.scheduled_tasks],
        "partially_scheduled_tasks": [asdict(item) for item in result.partially_scheduled_tasks],
        "unscheduled_tasks": [asdict(item) for item in result.unscheduled_tasks],
        "total_planned_minutes": result.total_planned_minutes,
        "daily_load": [asdict(item) for item in result.daily_load],
        "diagnostics": [asdict(item) for item in result.diagnostics],
    }


def _json_normalize(value):
    """Convert optimizer dataclasses to JSONField-safe primitive values."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _json_normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_normalize(item) for item in value]
    return value
