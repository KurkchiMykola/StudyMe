from collections import defaultdict
from datetime import datetime, time, timedelta, timezone as datetime_timezone
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import UserProfile
from apps.planning.models import StudySession, active_calendar_sessions
from apps.tasks.models import Task


def build_activity_report(user, period_days: int):
    """Aggregate planned and actual work separately over a user-local date window."""
    now = timezone.now()
    timezone_name = UserProfile.objects.filter(user_id=user.pk).values_list("timezone", flat=True).first() or settings.TIME_ZONE
    user_timezone = ZoneInfo(timezone_name)
    today = now.astimezone(user_timezone).date()
    start_date = today - timedelta(days=period_days - 1)
    end_date = today + timedelta(days=1)
    start_at = datetime.combine(start_date, time.min, tzinfo=user_timezone)
    end_at = datetime.combine(end_date, time.min, tzinfo=user_timezone)

    task_counts = Task.objects.filter(user_id=user.pk).aggregate(
        total=Count("id", filter=~Q(status=Task.Status.ARCHIVED)),
        completed=Count("id", filter=Q(status=Task.Status.COMPLETED)),
        active=Count("id", filter=Q(status__in=(Task.Status.NEW, Task.Status.IN_PROGRESS))),
        overdue=Count(
            "id",
            filter=Q(status__in=(Task.Status.NEW, Task.Status.IN_PROGRESS), deadline__lt=now),
        ),
    )
    total = task_counts["total"] or 0
    completed = task_counts["completed"] or 0
    task_counts["completion_percent"] = round(completed / total * 100, 1) if total else 0

    sessions = StudySession.objects.filter(
        user_id=user.pk,
        start_at__gte=start_at,
        start_at__lt=end_at,
    ).exclude(status=StudySession.Status.CANCELLED).filter(
        Q(source=StudySession.Source.MANUAL) | Q(plan__activated_at__isnull=False)
    ).select_related("task__subject", "plan").order_by("start_at", "id")

    daily = {
        (start_date + timedelta(days=offset)).isoformat(): {
            "date": (start_date + timedelta(days=offset)).isoformat(),
            "planned_minutes": 0,
            "actual_minutes": 0,
            "completed_sessions": 0,
        }
        for offset in range(period_days)
    }
    subjects = {}
    planned_total = 0
    actual_total = 0
    completed_planned_sessions = 0
    for session in sessions:
        day_key = session.start_at.astimezone(user_timezone).date().isoformat()
        planned_minutes = int((session.end_at.astimezone(datetime_timezone.utc) - session.start_at.astimezone(datetime_timezone.utc)).total_seconds() // 60)
        actual_minutes = (
            session.actual_duration_minutes or 0
            if session.status == StudySession.Status.COMPLETED
            else 0
        )
        row = daily[day_key]
        row["planned_minutes"] += planned_minutes
        row["actual_minutes"] += actual_minutes
        if actual_minutes:
            row["completed_sessions"] += 1
        planned_total += planned_minutes
        actual_total += actual_minutes

        subject_id = session.task.subject_id
        subject = subjects.setdefault(subject_id, {
            "subject_id": subject_id,
            "subject_name": session.task.subject.name,
            "color": session.task.subject.color,
            "planned_minutes": 0,
            "actual_minutes": 0,
        })
        subject["planned_minutes"] += planned_minutes
        subject["actual_minutes"] += actual_minutes
        if session.source == StudySession.Source.OPTIMIZER and session.plan_id and session.status == StudySession.Status.COMPLETED:
            completed_planned_sessions += 1

    weekly = {}
    for row in daily.values():
        day = datetime.fromisoformat(row["date"]).date()
        week_start = day - timedelta(days=day.weekday())
        key = week_start.isoformat()
        bucket = weekly.setdefault(key, {"week_start": key, "planned_minutes": 0, "actual_minutes": 0, "completed_sessions": 0})
        for metric in ("planned_minutes", "actual_minutes", "completed_sessions"):
            bucket[metric] += row[metric]

    subjects_result = list(subjects.values())
    for subject in subjects_result:
        subject["planned_share_percent"] = round(subject["planned_minutes"] / planned_total * 100, 1) if planned_total else 0
        subject["actual_share_percent"] = round(subject["actual_minutes"] / actual_total * 100, 1) if actual_total else 0

    return {
        "timezone": timezone_name,
        "period_days": period_days,
        "start_date": start_date.isoformat(),
        "end_date": today.isoformat(),
        "task_stats": task_counts,
        "daily_activity": list(daily.values()),
        "weekly_activity": list(weekly.values()),
        "subject_distribution": sorted(subjects_result, key=lambda item: (-item["planned_minutes"], item["subject_name"])),
        "planning_efficiency": {
            "planned_minutes": planned_total,
            "actual_minutes": actual_total,
            "difference_minutes": actual_total - planned_total,
            "completed_planned_sessions": completed_planned_sessions,
        },
    }


def build_dashboard_summary(user):
    """Build owner-scoped dashboard aggregates without loading all user tasks."""
    now = timezone.now()
    profile = UserProfile.objects.filter(user_id=user.pk).only("timezone").first()
    timezone_name = profile.timezone if profile else settings.TIME_ZONE
    user_timezone = ZoneInfo(timezone_name)
    local_now = now.astimezone(user_timezone)
    today = local_now.date()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=7)
    today_start_at = datetime.combine(today, time.min, tzinfo=user_timezone)
    tomorrow_start_at = datetime.combine(today + timedelta(days=1), time.min, tzinfo=user_timezone)
    week_start_at = datetime.combine(week_start, time.min, tzinfo=user_timezone)
    week_end_at = datetime.combine(week_end, time.min, tzinfo=user_timezone)

    owned_tasks = Task.objects.filter(user_id=user.pk)
    counts = owned_tasks.aggregate(
        total=Count("id", filter=~Q(status=Task.Status.ARCHIVED)),
        completed=Count("id", filter=Q(status=Task.Status.COMPLETED)),
        in_progress=Count("id", filter=Q(status=Task.Status.IN_PROGRESS)),
        new=Count("id", filter=Q(status=Task.Status.NEW)),
        overdue=Count(
            "id",
            filter=Q(deadline__lt=now, status__in=(Task.Status.NEW, Task.Status.IN_PROGRESS)),
        ),
    )
    total_tasks = counts["total"] or 0
    completed_tasks = counts["completed"] or 0
    counts["completion_percent"] = round((completed_tasks / total_tasks) * 100, 1) if total_tasks else 0

    upcoming_deadlines = list(
        owned_tasks.filter(
            status__in=(Task.Status.NEW, Task.Status.IN_PROGRESS),
            deadline__isnull=False,
        ).select_related("subject").order_by("deadline", "-priority", "id")[:5]
    )

    visible_sessions = active_calendar_sessions(user).select_related("task__subject", "plan")
    today_sessions = visible_sessions.filter(
        start_at__gte=today_start_at,
        start_at__lt=tomorrow_start_at,
        status__in=(StudySession.Status.PLANNED, StudySession.Status.IN_PROGRESS, StudySession.Status.COMPLETED),
    ).order_by("start_at", "id")

    weekly_sessions = visible_sessions.filter(
        start_at__lt=week_end_at,
        end_at__gt=week_start_at,
        status__in=(StudySession.Status.PLANNED, StudySession.Status.IN_PROGRESS),
    ).order_by("start_at", "id")
    daily_load = defaultdict(lambda: {"planned_minutes": 0, "session_count": 0})
    for session in weekly_sessions:
        local_date = session.start_at.astimezone(user_timezone).date()
        elapsed = session.end_at.astimezone(datetime_timezone.utc) - session.start_at.astimezone(datetime_timezone.utc)
        duration_minutes = int(elapsed.total_seconds() // 60)
        daily_load[local_date]["planned_minutes"] += duration_minutes
        daily_load[local_date]["session_count"] += 1

    weekly_rows = []
    for day_offset in range(7):
        day = week_start + timedelta(days=day_offset)
        row = daily_load[day]
        weekly_rows.append({"date": day.isoformat(), **row})

    planned_week_minutes = sum(item["planned_minutes"] for item in weekly_rows)

    return {
        "timezone": timezone_name,
        "today": today.isoformat(),
        "week": {"start_date": week_start.isoformat(), "end_date": (week_end - timedelta(days=1)).isoformat()},
        "task_stats": counts,
        "upcoming_deadlines": [_serialize_task(task, now) for task in upcoming_deadlines],
        "today_sessions": [_serialize_session(session) for session in today_sessions],
        "weekly_load": weekly_rows,
        "weekly_planned_minutes": planned_week_minutes,
    }


def _serialize_task(task, now):
    return {
        "id": task.pk,
        "title": task.title,
        "subject_id": task.subject_id,
        "subject_name": task.subject.name,
        "subject_color": task.subject.color,
        "priority": task.priority,
        "deadline": task.deadline.isoformat() if task.deadline else None,
        "status": task.status,
        "is_overdue": bool(
            task.deadline
            and task.deadline < now
            and task.status in (Task.Status.NEW, Task.Status.IN_PROGRESS)
        ),
    }


def _serialize_session(session):
    elapsed = session.end_at.astimezone(datetime_timezone.utc) - session.start_at.astimezone(datetime_timezone.utc)
    return {
        "id": session.pk,
        "task_id": session.task_id,
        "task_title": session.task.title,
        "subject_name": session.task.subject.name,
        "subject_color": session.task.subject.color,
        "start_at": session.start_at.isoformat(),
        "end_at": session.end_at.isoformat(),
        "duration_minutes": int(elapsed.total_seconds() // 60),
        "status": session.status,
        "source": session.source,
        "plan_id": session.plan_id,
    }
