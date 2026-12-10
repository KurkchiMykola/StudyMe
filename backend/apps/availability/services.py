"""Availability calculation shared by the API and future planning services."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone as datetime_timezone
from zoneinfo import ZoneInfo

from apps.availability.models import AvailabilityException, AvailabilityRule


@dataclass(frozen=True)
class AvailableInterval:
    """One available interval, represented as timezone-aware local datetimes."""

    start_at: datetime
    end_at: datetime

    @property
    def duration_minutes(self) -> int:
        return int((self.end_at.astimezone(datetime_timezone.utc) - self.start_at.astimezone(datetime_timezone.utc)).total_seconds() // 60)


def get_user_available_intervals(user, start_date: date, end_date: date) -> list[AvailableInterval]:
    """Return available intervals for an inclusive local-date range.

    ``replace`` intervals replace that day's weekly schedule, ``add`` intervals
    are then unioned in, and ``block`` intervals are subtracted last. The
    returned datetimes use the user's IANA timezone and are aware, so callers
    such as the planner can consume them without recalculating availability.
    """
    if not isinstance(start_date, date) or isinstance(start_date, datetime):
        raise ValueError("start_date must be a date")
    if not isinstance(end_date, date) or isinstance(end_date, datetime):
        raise ValueError("end_date must be a date")
    if end_date < start_date:
        raise ValueError("end_date must be on or after start_date")

    profile = getattr(user, "profile", None)
    timezone_name = getattr(profile, "timezone", "Europe/Kyiv")
    local_timezone = ZoneInfo(timezone_name)

    rules_by_weekday: dict[int, list[AvailabilityRule]] = {}
    for rule in AvailabilityRule.objects.filter(user=user, is_active=True).order_by("weekday", "start_time"):
        rules_by_weekday.setdefault(rule.weekday, []).append(rule)

    exceptions_by_date: dict[date, list[AvailabilityException]] = {}
    exceptions = AvailabilityException.objects.filter(user=user, date__range=(start_date, end_date)).order_by(
        "date", "start_time", "id"
    )
    for exception in exceptions:
        exceptions_by_date.setdefault(exception.date, []).append(exception)

    available: list[AvailableInterval] = []
    current_date = start_date
    while current_date <= end_date:
        day_exceptions = exceptions_by_date.get(current_date, [])
        replacements = [item for item in day_exceptions if item.type == AvailabilityException.Type.REPLACE]
        additions = [item for item in day_exceptions if item.type == AvailabilityException.Type.ADD]
        blocks = [item for item in day_exceptions if item.type == AvailabilityException.Type.BLOCK]

        if replacements:
            intervals = [_exception_range(current_date, item, local_timezone) for item in replacements]
        else:
            intervals = [
                _range(current_date, rule.start_time, rule.end_time, local_timezone)
                for rule in rules_by_weekday.get(current_date.weekday(), [])
            ]

        intervals.extend(_exception_range(current_date, item, local_timezone) for item in additions)
        intervals = _merge(intervals)
        for block in blocks:
            intervals = _subtract(intervals, _exception_range(current_date, block, local_timezone))

        available.extend(
            AvailableInterval(start_at=start.astimezone(local_timezone), end_at=end.astimezone(local_timezone))
            for start, end in intervals
        )
        current_date += timedelta(days=1)

    return available


def _range(day: date, start_time: time, end_time: time, local_timezone: ZoneInfo) -> tuple[datetime, datetime]:
    start = datetime.combine(day, start_time, tzinfo=local_timezone)
    end = datetime.combine(day, end_time, tzinfo=local_timezone)
    return start.astimezone(datetime_timezone.utc), end.astimezone(datetime_timezone.utc)


def _exception_range(day: date, exception: AvailabilityException, local_timezone: ZoneInfo) -> tuple[datetime, datetime]:
    if exception.is_all_day:
        start = datetime.combine(day, time.min, tzinfo=local_timezone)
        end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=local_timezone)
        return start.astimezone(datetime_timezone.utc), end.astimezone(datetime_timezone.utc)
    return _range(day, exception.start_time, exception.end_time, local_timezone)


def _merge(intervals: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    merged: list[tuple[datetime, datetime]] = []
    for start, end in sorted(intervals):
        if end <= start:
            continue
        if merged and start <= merged[-1][1]:
            previous_start, previous_end = merged[-1]
            merged[-1] = (previous_start, max(previous_end, end))
        else:
            merged.append((start, end))
    return merged


def _subtract(
    intervals: list[tuple[datetime, datetime]], blocked: tuple[datetime, datetime]
) -> list[tuple[datetime, datetime]]:
    blocked_start, blocked_end = blocked
    remaining: list[tuple[datetime, datetime]] = []
    for start, end in intervals:
        if blocked_end <= start or blocked_start >= end:
            remaining.append((start, end))
            continue
        if blocked_start > start:
            remaining.append((start, min(blocked_start, end)))
        if blocked_end < end:
            remaining.append((max(blocked_end, start), end))
    return remaining
