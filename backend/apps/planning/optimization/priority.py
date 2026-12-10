"""Task urgency and objective weights, isolated for direct unit testing."""

from datetime import datetime, timezone
from math import isfinite

FULL_COMPLETION_BONUS_FACTOR = 0.25


def calculate_days_until_deadline(deadline: datetime | None, now: datetime) -> float | None:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    if deadline is None:
        return None
    if deadline.tzinfo is None or deadline.utcoffset() is None:
        raise ValueError("deadline must be timezone-aware")
    seconds = (deadline.astimezone(timezone.utc) - now.astimezone(timezone.utc)).total_seconds()
    return max(0.0, seconds / 86_400.0)


def calculate_task_weight(
    priority: int,
    deadline: datetime | None,
    now: datetime,
    alpha: float = 0.6,
    beta: float = 0.4,
) -> float:
    """Compute W = alpha * priority/5 + beta/(1 + days until deadline)."""
    if isinstance(priority, bool) or not isinstance(priority, int) or priority not in range(1, 6):
        raise ValueError("priority must be between 1 and 5")
    if not isfinite(alpha) or not isfinite(beta) or alpha < 0 or beta < 0 or abs(alpha + beta - 1.0) > 1e-9:
        raise ValueError("alpha and beta must be non-negative and sum to 1")

    days_until = calculate_days_until_deadline(deadline, now)
    urgency = 0.0 if days_until is None else 1.0 / (1.0 + days_until)
    return alpha * (priority / 5.0) + beta * urgency


def calculate_completion_bonus(weight: float, required_slots: int) -> float:
    if not isfinite(weight) or weight < 0:
        raise ValueError("weight must be finite and non-negative")
    if isinstance(required_slots, bool) or not isinstance(required_slots, int) or required_slots < 1:
        raise ValueError("required_slots must be a positive integer")
    return FULL_COMPLETION_BONUS_FACTOR * weight * required_slots
