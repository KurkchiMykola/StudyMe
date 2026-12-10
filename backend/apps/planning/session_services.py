"""Transactional operations and scheduling validation for StudySession."""

from datetime import datetime, time, timedelta, timezone as datetime_timezone
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from apps.accounts.models import UserProfile
from apps.availability.services import get_user_available_intervals
from apps.planning.models import StudyPlan, StudySession, active_calendar_sessions
from apps.tasks.models import Task


class SessionConflict(APIException):
    status_code = 409
    default_code = "session_conflict"
    default_detail = "Навчальна сесія конфліктує з наявним розкладом або має неприпустимий стан."


def create_manual_session(user, values) -> StudySession:
    with transaction.atomic():
        _lock_owner_and_profile(user.pk)
        task = Task.objects.get(pk=values["task"].pk, user_id=user.pk)
        start_at, end_at = values["start_at"], values["end_at"]
        _validate_scheduled_interval(user.pk, start_at, end_at)
        _ensure_no_overlap(user.pk, start_at, end_at)
        session = StudySession(
            user_id=user.pk,
            task=task,
            plan=None,
            start_at=start_at,
            end_at=end_at,
            notes=values.get("notes", ""),
            source=StudySession.Source.MANUAL,
            status=StudySession.Status.PLANNED,
        )
        _save_validated(session)
        return session


def update_study_session(user, session_id, values) -> StudySession:
    with transaction.atomic():
        _lock_owner_and_profile(user.pk)
        session = _get_session_for_update(user.pk, session_id)
        _ensure_session_is_active(session)
        if session.status not in StudySession.ACTIVE_STATUSES:
            raise SessionConflict("Завершену або скасовану сесію редагувати не можна.")

        task = values.pop("task", None)
        if task is not None:
            if session.source != StudySession.Source.MANUAL or session.plan_id is not None:
                raise ValidationError({"task": "Для сесії навчального плану завдання змінити не можна."})
            session.task = Task.objects.get(pk=task.pk, user_id=user.pk)

        schedule_changed = "start_at" in values or "end_at" in values
        for field in ("start_at", "end_at", "notes"):
            if field in values:
                setattr(session, field, values[field])
        if schedule_changed:
            _validate_scheduled_interval(user.pk, session.start_at, session.end_at, exclude_session_id=session.pk)
            _ensure_no_overlap(
                user.pk,
                session.start_at,
                session.end_at,
                exclude_session_id=session.pk,
            )
        _save_validated(session)
        return session


def complete_study_session(user, session_id, actual_duration_minutes: int) -> StudySession:
    with transaction.atomic():
        _lock_owner_and_profile(user.pk)
        session = _get_session_for_update(user.pk, session_id)
        _ensure_session_is_active(session)
        if session.status not in StudySession.ACTIVE_STATUSES:
            raise SessionConflict("Виконати можна лише заплановану або поточну сесію.")
        if session.start_at > timezone.now():
            raise SessionConflict("Майбутню сесію не можна позначити виконаною до її початку.")
        session.status = StudySession.Status.COMPLETED
        session.actual_duration_minutes = actual_duration_minutes
        _save_validated(session)
        return session


def cancel_study_session(user, session_id) -> StudySession:
    with transaction.atomic():
        _lock_owner_and_profile(user.pk)
        session = _get_session_for_update(user.pk, session_id)
        if session.status == StudySession.Status.CANCELLED:
            return session
        _ensure_session_is_active(session)
        if session.status == StudySession.Status.COMPLETED:
            raise SessionConflict("Завершену сесію не можна скасувати.")
        session.status = StudySession.Status.CANCELLED
        _save_validated(session)
        return session


def _lock_owner_and_profile(user_id):
    get_user_model().objects.select_for_update().get(pk=user_id)
    UserProfile.objects.get_or_create(user_id=user_id)
    UserProfile.objects.select_for_update().get(user_id=user_id)


def _get_session_for_update(user_id, session_id):
    try:
        session = StudySession.objects.select_for_update().get(pk=session_id, user_id=user_id)
    except StudySession.DoesNotExist as exc:
        from django.http import Http404

        raise Http404 from exc
    if session.plan_id:
        try:
            session.plan = StudyPlan.objects.select_for_update().get(pk=session.plan_id, user_id=user_id)
        except StudyPlan.DoesNotExist:
            session.plan = None
    return session


def _ensure_session_is_active(session):
    if session.source == StudySession.Source.OPTIMIZER and (
        session.plan_id is None
        or session.plan is None
        or session.plan.status != StudyPlan.Status.ACTIVE
    ):
        raise SessionConflict("Сесія чернеткового або архівного плану не може виконуватися як активна.")
    if session.plan_id and (session.plan is None or session.plan.status != StudyPlan.Status.ACTIVE):
        raise SessionConflict("Сесія чернеткового або архівного плану не може виконуватися як активна.")


def _ensure_no_overlap(user_id, start_at, end_at, *, exclude_session_id=None):
    conflicts = active_calendar_sessions(get_user_model().objects.get(pk=user_id)).exclude(
        status=StudySession.Status.CANCELLED
    ).filter(start_at__lt=end_at, end_at__gt=start_at)
    if exclude_session_id:
        conflicts = conflicts.exclude(pk=exclude_session_id)
    if conflicts.exists():
        raise SessionConflict("Цей час перетинається з іншою навчальною сесією.")


def _validate_scheduled_interval(user_id, start_at, end_at, *, exclude_session_id=None):
    if not timezone.is_aware(start_at) or not timezone.is_aware(end_at):
        raise ValidationError("Початок і кінець сесії мають містити часовий пояс.")
    start_utc = start_at.astimezone(datetime_timezone.utc)
    end_utc = end_at.astimezone(datetime_timezone.utc)
    duration_seconds = (end_utc - start_utc).total_seconds()
    if duration_seconds <= 0:
        raise ValidationError({"end_at": "Час завершення має бути пізніше за початок."})
    if duration_seconds % (30 * 60) != 0:
        raise ValidationError({"end_at": "Тривалість сесії має бути кратною 30 хвилинам."})
    if start_at.second or start_at.microsecond or start_at.minute not in (0, 30):
        raise ValidationError({"start_at": "Початок сесії має припадати на 00 або 30 хвилин."})
    if end_at.second or end_at.microsecond or end_at.minute not in (0, 30):
        raise ValidationError({"end_at": "Кінець сесії має припадати на 00 або 30 хвилин."})
    if start_at <= timezone.now():
        raise ValidationError({"start_at": "Запланована сесія має починатися в майбутньому."})

    profile = UserProfile.objects.get(user_id=user_id)
    duration_minutes = int(duration_seconds // 60)
    if duration_minutes > profile.max_session_minutes:
        raise ValidationError({"end_at": f"Одна сесія не може перевищувати {profile.max_session_minutes} хвилин."})

    local_timezone = ZoneInfo(profile.timezone)
    local_start = start_at.astimezone(local_timezone)
    local_end = end_at.astimezone(local_timezone)
    if local_start.date() != local_end.date():
        raise ValidationError({"end_at": "Сесія має завершитися в той самий локальний календарний день."})
    available = get_user_available_intervals(
        get_user_model().objects.select_related("profile").get(pk=user_id),
        local_start.date(),
        local_end.date(),
    )
    if not any(
        item.start_at.astimezone(datetime_timezone.utc) <= start_utc
        and item.end_at.astimezone(datetime_timezone.utc) >= end_utc
        for item in available
    ):
        raise ValidationError({"start_at": "Цей час не входить до вашої доступності для навчання."})

    day_start = datetime.combine(local_start.date(), time.min, tzinfo=local_timezone).astimezone(datetime_timezone.utc)
    day_end = datetime.combine(local_start.date() + timedelta(days=1), time.min, tzinfo=local_timezone).astimezone(datetime_timezone.utc)
    existing = active_calendar_sessions(get_user_model().objects.get(pk=user_id)).filter(
        status__in=(StudySession.Status.PLANNED, StudySession.Status.IN_PROGRESS, StudySession.Status.COMPLETED),
        start_at__lt=day_end,
        end_at__gt=day_start,
    )
    if exclude_session_id:
        existing = existing.exclude(pk=exclude_session_id)
    occupied_intervals = [(start_utc, end_utc)]
    for session in existing:
        occupied_intervals.append(
            (session.start_at.astimezone(datetime_timezone.utc), session.end_at.astimezone(datetime_timezone.utc))
        )
    slot_count = int((day_end - day_start).total_seconds() // (30 * 60))
    occupied_slots = []
    for slot_index in range(slot_count):
        slot_start = day_start + timedelta(minutes=30 * slot_index)
        slot_end = slot_start + timedelta(minutes=30)
        occupied_slots.append(any(start < slot_end and end > slot_start for start, end in occupied_intervals))
    clipped_intervals = sorted(
        (max(day_start, start), min(day_end, end))
        for start, end in occupied_intervals
        if start < day_end and end > day_start
    )
    occupied_seconds = 0
    merged_end = None
    for interval_start, interval_end in clipped_intervals:
        if merged_end is None or interval_start > merged_end:
            occupied_seconds += (interval_end - interval_start).total_seconds()
            merged_end = interval_end
        elif interval_end > merged_end:
            occupied_seconds += (interval_end - merged_end).total_seconds()
            merged_end = interval_end
    if occupied_seconds > profile.max_daily_minutes * 60:
        raise ValidationError({"end_at": f"Денне навантаження не може перевищувати {profile.max_daily_minutes} хвилин."})
    consecutive_window = profile.max_session_minutes // 30 + 1
    if any(
        all(occupied_slots[index:index + consecutive_window])
        for index in range(max(0, slot_count - consecutive_window + 1))
    ):
        raise ValidationError({"start_at": "Після максимальної безперервної роботи потрібна перерва щонайменше 30 хвилин."})


def _save_validated(session):
    try:
        session.save()
    except DjangoValidationError as exc:
        raise ValidationError(getattr(exc, "message_dict", exc.messages)) from exc
