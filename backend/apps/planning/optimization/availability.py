"""Availability and fixed-session checks for calendar slots."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from apps.planning.optimization.types import AvailabilityInterval, FixedSessionInput

UTC = timezone.utc


def slot_is_available(slot, intervals: tuple[AvailabilityInterval, ...]) -> bool:
    slot_start = as_utc(slot.start_at)
    slot_end = as_utc(slot.end_at)
    return any(as_utc(interval.start_at) <= slot_start and slot_end <= as_utc(interval.end_at) for interval in intervals)


def is_fixed_session(session: FixedSessionInput) -> bool:
    if session.status == "cancelled":
        return False
    # Future optimizer sessions belong to the plan being replaced. The optimizer
    # is proposal-only, so they are not treated as immutable occupied time.
    return not (session.source == "optimizer" and session.status == "planned")


def sessions_overlapping_horizon(
    sessions: tuple[FixedSessionInput, ...], start_at: datetime, end_at: datetime
) -> tuple[FixedSessionInput, ...]:
    start_utc, end_utc = as_utc(start_at), as_utc(end_at)
    return tuple(
        session
        for session in sessions
        if is_fixed_session(session)
        and as_utc(session.start_at) < end_utc
        and as_utc(session.end_at) > start_utc
    )


def slot_overlaps_fixed_session(slot, sessions: tuple[FixedSessionInput, ...]) -> bool:
    slot_start, slot_end = as_utc(slot.start_at), as_utc(slot.end_at)
    return any(as_utc(session.start_at) < slot_end and as_utc(session.end_at) > slot_start for session in sessions)


def fixed_seconds_by_local_day(
    sessions: tuple[FixedSessionInput, ...], days: tuple[date, ...], local_timezone: ZoneInfo
) -> dict[date, float]:
    result: dict[date, float] = {}
    for day in days:
        day_start = datetime.combine(day, time.min, tzinfo=local_timezone).astimezone(UTC)
        day_end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=local_timezone).astimezone(UTC)
        seconds = 0.0
        for session in sessions:
            overlap_start = max(day_start, as_utc(session.start_at))
            overlap_end = min(day_end, as_utc(session.end_at))
            if overlap_end > overlap_start:
                seconds += (overlap_end - overlap_start).total_seconds()
        result[day] = seconds
    return result


def as_utc(value: datetime) -> datetime:
    return value.astimezone(UTC)
