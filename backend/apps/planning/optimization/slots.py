"""Local-calendar slot generation and task-specific slot eligibility."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from apps.planning.optimization.availability import (
    as_utc,
    sessions_overlapping_horizon,
    slot_is_available,
    slot_overlaps_fixed_session,
)
from apps.planning.optimization.types import FixedSessionInput, OptimizationInput, TaskStatus

SLOT_MINUTES = 30
SLOT_SECONDS = SLOT_MINUTES * 60
SLOT_DELTA = timedelta(minutes=SLOT_MINUTES)


@dataclass(frozen=True)
class TimeSlot:
    index: int
    start_at: datetime
    end_at: datetime
    local_date: date


@dataclass(frozen=True)
class TaskSlotStats:
    available_slots: int
    future_available_slots: int
    before_deadline_slots: int
    blocked_by_fixed_sessions: int
    eligible_slot_indices: tuple[int, ...]


@dataclass(frozen=True)
class CandidateSlots:
    calendar_slots: tuple[TimeSlot, ...]
    fixed_sessions: tuple[FixedSessionInput, ...]
    eligible_by_task: dict[int, tuple[int, ...]]
    stats_by_task: dict[int, TaskSlotStats]
    local_timezone: ZoneInfo
    now: datetime


def generate_calendar_slots(start_date: date, end_date: date, timezone_name: str) -> tuple[TimeSlot, ...]:
    """Generate every 30-minute real-time slot in inclusive local dates.

    Building the grid in UTC from local midnights naturally creates 46 or 50
    slots on daylight-saving transition days while retaining local aware times.
    """
    local_timezone = ZoneInfo(timezone_name)
    horizon_start = datetime.combine(start_date, time.min, tzinfo=local_timezone).astimezone(timezone.utc)
    horizon_end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=local_timezone).astimezone(timezone.utc)

    slots: list[TimeSlot] = []
    cursor = horizon_start
    while cursor + SLOT_DELTA <= horizon_end:
        local_start = cursor.astimezone(local_timezone)
        local_end = (cursor + SLOT_DELTA).astimezone(local_timezone)
        slots.append(TimeSlot(len(slots), local_start, local_end, local_start.date()))
        cursor += SLOT_DELTA
    return tuple(slots)


def prepare_candidate_slots(request: OptimizationInput) -> CandidateSlots:
    local_timezone = ZoneInfo(request.timezone)
    calendar_slots = generate_calendar_slots(request.start_date, request.end_date, request.timezone)
    now = request.now or datetime.now(timezone.utc)
    now_utc = as_utc(now)

    if calendar_slots:
        fixed_sessions = sessions_overlapping_horizon(
            request.fixed_sessions,
            calendar_slots[0].start_at,
            calendar_slots[-1].end_at,
        )
    else:
        fixed_sessions = ()

    eligible_by_task: dict[int, tuple[int, ...]] = {}
    stats_by_task: dict[int, TaskSlotStats] = {}
    active_statuses = {TaskStatus.NEW.value, TaskStatus.IN_PROGRESS.value}

    for task_index, task in enumerate(request.tasks):
        eligible: list[int] = []
        available_count = 0
        future_available_count = 0
        before_deadline_count = 0
        fixed_conflict_count = 0

        for slot in calendar_slots:
            if not slot_is_available(slot, request.available_intervals):
                continue
            available_count += 1
            if as_utc(slot.start_at) < now_utc:
                continue
            future_available_count += 1
            if task.deadline is not None and as_utc(slot.end_at) > as_utc(task.deadline):
                continue
            before_deadline_count += 1
            if slot_overlaps_fixed_session(slot, fixed_sessions):
                fixed_conflict_count += 1
                continue
            if task.status in active_statuses:
                eligible.append(slot.index)

        slot_indices = tuple(eligible)
        eligible_by_task[task_index] = slot_indices
        stats_by_task[task_index] = TaskSlotStats(
            available_slots=available_count,
            future_available_slots=future_available_count,
            before_deadline_slots=before_deadline_count,
            blocked_by_fixed_sessions=fixed_conflict_count,
            eligible_slot_indices=slot_indices,
        )

    return CandidateSlots(
        calendar_slots=calendar_slots,
        fixed_sessions=fixed_sessions,
        eligible_by_task=eligible_by_task,
        stats_by_task=stats_by_task,
        local_timezone=local_timezone,
        now=now,
    )
