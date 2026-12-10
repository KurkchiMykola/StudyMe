"""Plain Python input and output types for schedule optimization."""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from enum import Enum
from math import isfinite
from typing import TypeAlias
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

TaskId: TypeAlias = int | str


class TaskStatus(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class SolverStatus(str, Enum):
    OPTIMAL = "optimal"
    FEASIBLE = "feasible"
    INFEASIBLE = "infeasible"
    NOT_SOLVED = "not_solved"


@dataclass(frozen=True)
class AvailabilityInterval:
    """One timezone-aware interval already resolved from weekly rules/exceptions."""

    start_at: datetime
    end_at: datetime

    def __post_init__(self):
        _validate_aware(self.start_at, "availability start_at")
        _validate_aware(self.end_at, "availability end_at")
        if _utc(self.end_at) <= _utc(self.start_at):
            raise ValueError("Availability interval end_at must be later than start_at")


@dataclass(frozen=True)
class TaskInput:
    id: TaskId
    title: str
    remaining_minutes: int
    priority: int
    deadline: datetime | None = None
    status: str = TaskStatus.NEW.value

    def __post_init__(self):
        if isinstance(self.id, bool) or not isinstance(self.id, (int, str)):
            raise ValueError("Task id must be an integer or string")
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("Task title cannot be empty")
        if (
            isinstance(self.remaining_minutes, bool)
            or not isinstance(self.remaining_minutes, int)
            or self.remaining_minutes <= 0
            or self.remaining_minutes % 30
        ):
            raise ValueError("Task remaining_minutes must be positive and divisible by 30")
        if isinstance(self.priority, bool) or not isinstance(self.priority, int) or self.priority not in range(1, 6):
            raise ValueError("Task priority must be between 1 and 5")
        if self.status not in {item.value for item in TaskStatus}:
            raise ValueError("Task status must be new, in_progress, completed, or archived")
        if self.deadline is not None:
            _validate_aware(self.deadline, "task deadline")


@dataclass(frozen=True)
class FixedSessionInput:
    """Existing session input. Planned optimizer sessions are replaceable."""

    start_at: datetime
    end_at: datetime
    status: str = "planned"
    source: str = "manual"

    def __post_init__(self):
        _validate_aware(self.start_at, "fixed session start_at")
        _validate_aware(self.end_at, "fixed session end_at")
        if _utc(self.end_at) <= _utc(self.start_at):
            raise ValueError("Fixed session end_at must be later than start_at")
        if self.status not in {"planned", "in_progress", "completed", "cancelled"}:
            raise ValueError("Fixed session status is invalid")
        if self.source not in {"manual", "optimizer"}:
            raise ValueError("Fixed session source is invalid")


@dataclass(frozen=True)
class OptimizationInput:
    tasks: tuple[TaskInput, ...]
    timezone: str
    available_intervals: tuple[AvailabilityInterval, ...]
    start_date: date
    end_date: date
    max_daily_minutes: int
    max_session_minutes: int
    fixed_sessions: tuple[FixedSessionInput, ...] = ()
    alpha: float = 0.6
    beta: float = 0.4
    now: datetime | None = None
    time_limit_seconds: float = 10.0

    def __post_init__(self):
        if isinstance(self.start_date, datetime) or not isinstance(self.start_date, date):
            raise ValueError("start_date must be a date")
        if isinstance(self.end_date, datetime) or not isinstance(self.end_date, date):
            raise ValueError("end_date must be a date")
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        if isinstance(self.max_daily_minutes, bool) or not isinstance(self.max_daily_minutes, int) or self.max_daily_minutes <= 0:
            raise ValueError("max_daily_minutes must be positive")
        if isinstance(self.max_session_minutes, bool) or not isinstance(self.max_session_minutes, int) or self.max_session_minutes <= 0:
            raise ValueError("max_session_minutes must be positive")
        if not isinstance(self.timezone, str) or not self.timezone:
            raise ValueError("timezone must be a valid IANA timezone name")
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError, TypeError) as exc:
            raise ValueError("timezone must be a valid IANA timezone name") from exc
        if not isfinite(self.time_limit_seconds) or self.time_limit_seconds <= 0:
            raise ValueError("time_limit_seconds must be finite and positive")
        _validate_weights(self.alpha, self.beta)
        if self.now is not None:
            _validate_aware(self.now, "now")

        tasks = tuple(self.tasks)
        ids = [task.id for task in tasks]
        if len(set(ids)) != len(ids):
            raise ValueError("Task ids must be unique")
        object.__setattr__(self, "tasks", tasks)

        intervals = tuple(
            item if isinstance(item, AvailabilityInterval) else AvailabilityInterval(item.start_at, item.end_at)
            for item in self.available_intervals
        )
        object.__setattr__(self, "available_intervals", intervals)
        object.__setattr__(self, "fixed_sessions", tuple(self.fixed_sessions))


@dataclass(frozen=True)
class PlannedSession:
    task_id: TaskId
    task_title: str
    start_at: datetime
    end_at: datetime
    duration_minutes: int


@dataclass(frozen=True)
class TaskPlan:
    task_id: TaskId
    title: str
    required_minutes: int
    planned_minutes: int
    remaining_minutes: int
    weight: float
    status: str
    diagnostic_codes: tuple[str, ...] = ()


@dataclass(frozen=True)
class DailyLoad:
    date: date
    planned_minutes: int
    fixed_minutes: float
    total_minutes: float
    max_daily_minutes: int


@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str
    task_id: TaskId | None = None
    severity: str = "info"
    details: dict[str, int | float | str | bool] | None = None


@dataclass(frozen=True)
class OptimizationResult:
    solver_status: SolverStatus
    objective_value: float | None
    scheduled_tasks: tuple[TaskPlan, ...]
    partially_scheduled_tasks: tuple[TaskPlan, ...]
    unscheduled_tasks: tuple[TaskPlan, ...]
    sessions: tuple[PlannedSession, ...]
    total_planned_minutes: int
    daily_load: tuple[DailyLoad, ...]
    diagnostics: tuple[Diagnostic, ...]
    solver_message: str


def _validate_weights(alpha: float, beta: float) -> None:
    if not isfinite(alpha) or not isfinite(beta) or alpha < 0 or beta < 0:
        raise ValueError("alpha and beta must be finite non-negative weights")
    if abs(alpha + beta - 1.0) > 1e-9:
        raise ValueError("alpha + beta must equal 1")


def _validate_aware(value: datetime, field_name: str) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be a timezone-aware datetime")


def _utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)
