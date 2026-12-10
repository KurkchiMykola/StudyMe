"""Pure unittest suite: importing this module does not initialize Django."""

from datetime import date, datetime, time, timedelta, timezone
from itertools import product
import unittest

import pulp

from apps.planning.optimization.optimizer import optimize
from apps.planning.optimization.priority import (
    calculate_completion_bonus,
    calculate_days_until_deadline,
    calculate_task_weight,
)
from apps.planning.optimization.slots import SLOT_MINUTES, generate_calendar_slots
from apps.planning.optimization.solver import translate_solver_status
from apps.planning.optimization.types import (
    AvailabilityInterval,
    FixedSessionInput,
    OptimizationInput,
    SolverStatus,
    TaskInput,
)

UTC = timezone.utc
MONDAY = date(2026, 1, 5)
NOW = datetime(2026, 1, 5, 0, 0, tzinfo=UTC)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=UTC)


def available(day: date, start_hour: int, end_hour: int, start_minute: int = 0, end_minute: int = 0):
    return AvailabilityInterval(at(day, start_hour, start_minute), at(day, end_hour, end_minute))


def request(
    tasks,
    intervals,
    *,
    start_date=MONDAY,
    end_date=MONDAY,
    fixed_sessions=(),
    max_daily_minutes=240,
    max_session_minutes=120,
    timezone_name="UTC",
    now=NOW,
    alpha=0.6,
    beta=0.4,
):
    return OptimizationInput(
        tasks=tuple(tasks),
        timezone=timezone_name,
        available_intervals=tuple(intervals),
        start_date=start_date,
        end_date=end_date,
        max_daily_minutes=max_daily_minutes,
        max_session_minutes=max_session_minutes,
        fixed_sessions=tuple(fixed_sessions),
        alpha=alpha,
        beta=beta,
        now=now,
    )


class PriorityTests(unittest.TestCase):
    def test_priority_and_urgency_weight_formula(self):
        deadline = NOW + timedelta(days=1)
        weight = calculate_task_weight(4, deadline, NOW)
        self.assertAlmostEqual(weight, 0.6 * (4 / 5) + 0.4 * (1 / 2))

    def test_urgency_is_zero_without_deadline_and_clamped_for_overdue_deadline(self):
        self.assertIsNone(calculate_days_until_deadline(None, NOW))
        self.assertEqual(calculate_task_weight(5, None, NOW), 0.6)
        self.assertEqual(calculate_days_until_deadline(NOW - timedelta(days=4), NOW), 0)
        self.assertAlmostEqual(calculate_task_weight(1, NOW - timedelta(days=4), NOW), 0.6 * 0.2 + 0.4)

    def test_completion_bonus_scales_with_weight_and_required_slots(self):
        self.assertAlmostEqual(calculate_completion_bonus(0.8, 8), 1.6)

    def test_weight_parameters_must_sum_to_one(self):
        with self.assertRaises(ValueError):
            request([], [], alpha=0.6, beta=0.3)

    def test_task_duration_and_deadline_inputs_are_validated(self):
        with self.assertRaises(ValueError):
            TaskInput("invalid", "Not on the grid", 45, 3)
        with self.assertRaises(ValueError):
            TaskInput("naive", "Naive deadline", 30, 3, datetime(2026, 1, 5, 9))


class SlotGenerationTests(unittest.TestCase):
    def test_slots_are_timezone_aware_and_use_user_local_time(self):
        slots = generate_calendar_slots(MONDAY, MONDAY, "Europe/Kyiv")
        self.assertEqual(len(slots), 48)
        self.assertTrue(all(slot.start_at.tzinfo is not None and slot.end_at.tzinfo is not None for slot in slots))
        self.assertEqual(slots[18].start_at.strftime("%H:%M"), "09:00")
        self.assertEqual(slots[18].start_at.utcoffset(), timedelta(hours=2))


class OptimizationScenarioTests(unittest.TestCase):
    def test_one_task_is_scheduled_in_a_free_day(self):
        task = TaskInput("read", "Read chapter", 60, 3)
        result = optimize(request([task], [available(MONDAY, 9, 11)]))

        self.assertEqual(result.solver_status, SolverStatus.OPTIMAL)
        self.assertEqual(result.scheduled_tasks[0].task_id, "read")
        self.assertEqual(result.total_planned_minutes, 60)
        self.assertEqual(len(result.sessions), 1)

    def test_higher_priority_wins_even_against_a_smaller_full_completion_bonus(self):
        important = TaskInput("important", "Important long task", 60, 5)
        small = TaskInput("small", "Small low-priority task", 30, 1)
        result = optimize(request([important, small], [available(MONDAY, 9, 9, end_minute=30)]))

        self.assertEqual(result.partially_scheduled_tasks[0].task_id, "important")
        self.assertEqual(result.unscheduled_tasks[0].task_id, "small")

    def test_earlier_deadline_wins_when_tasks_have_equal_priority(self):
        early = TaskInput("early", "Due soon", 30, 3, at(MONDAY, 9, 30))
        later = TaskInput("later", "Due tomorrow", 30, 3, at(MONDAY + timedelta(days=1), 9))
        result = optimize(request([later, early], [available(MONDAY, 9, 9, end_minute=30)]))

        self.assertEqual(result.scheduled_tasks[0].task_id, "early")

    def test_eight_hour_task_is_split_into_multiple_sessions(self):
        task = TaskInput("large", "Eight hour assignment", 480, 4)
        intervals = [available(MONDAY, 9, 17), available(MONDAY + timedelta(days=1), 9, 17)]
        result = optimize(
            request(
                [task],
                intervals,
                end_date=MONDAY + timedelta(days=1),
                max_daily_minutes=240,
                max_session_minutes=120,
            )
        )

        self.assertEqual(result.scheduled_tasks[0].planned_minutes, 480)
        self.assertGreaterEqual(len(result.sessions), 4)
        self.assertTrue(all(session.duration_minutes <= 120 for session in result.sessions))

    def test_no_available_time_returns_diagnostic(self):
        result = optimize(request([TaskInput(1, "No slots", 60, 3)], []))

        self.assertEqual(result.total_planned_minutes, 0)
        self.assertEqual(result.unscheduled_tasks[0].diagnostic_codes, ("no_availability",))

    def test_overdue_deadline_is_not_scheduled(self):
        task = TaskInput("late", "Already overdue", 30, 5, NOW - timedelta(minutes=1))
        result = optimize(request([task], [available(MONDAY, 9, 10)]))

        self.assertEqual(result.unscheduled_tasks[0].diagnostic_codes, ("deadline_passed",))

    def test_insufficient_time_before_deadline_produces_partial_plan(self):
        task = TaskInput("short", "Needs an hour", 60, 3, at(MONDAY, 9, 30))
        result = optimize(request([task], [available(MONDAY, 9, 10)]))

        self.assertEqual(result.partially_scheduled_tasks[0].planned_minutes, 30)
        self.assertEqual(result.partially_scheduled_tasks[0].remaining_minutes, 30)

    def test_past_calendar_slots_are_not_scheduled(self):
        task = TaskInput("now", "Start from now", 60, 3)
        result = optimize(request([task], [available(MONDAY, 9, 11)], now=at(MONDAY, 10)))

        self.assertEqual(result.sessions[0].start_at.astimezone(UTC), at(MONDAY, 10))

    def test_slots_do_not_overlap_each_other_and_daily_limit_is_respected(self):
        tasks = [TaskInput("a", "A", 120, 4), TaskInput("b", "B", 120, 3)]
        result = optimize(request(tasks, [available(MONDAY, 9, 13)], max_daily_minutes=60))

        self.assertEqual(result.total_planned_minutes, 60)
        self.assertEqual(result.daily_load[0].total_minutes, 60)
        ordered = sorted(result.sessions, key=lambda session: session.start_at.astimezone(UTC))
        for previous, current in zip(ordered, ordered[1:]):
            self.assertLessEqual(previous.end_at.astimezone(UTC), current.start_at.astimezone(UTC))

    def test_mandatory_break_is_global_across_different_tasks(self):
        tasks = [TaskInput("a", "A", 60, 5), TaskInput("b", "B", 60, 4)]
        result = optimize(request(tasks, [available(MONDAY, 9, 12)], max_daily_minutes=240, max_session_minutes=60))
        occupied = set()
        start = at(MONDAY, 9)
        for session in result.sessions:
            cursor = session.start_at.astimezone(UTC)
            while cursor < session.end_at.astimezone(UTC):
                occupied.add(int((cursor - start).total_seconds() // (SLOT_MINUTES * 60)))
                cursor += timedelta(minutes=SLOT_MINUTES)

        self.assertEqual(result.total_planned_minutes, 120)
        for index in range(4):
            self.assertLessEqual(sum(index + offset in occupied for offset in range(3)), 2)

    def test_task_without_deadline_is_schedulable_and_has_no_urgency(self):
        result = optimize(request([TaskInput("open", "No deadline", 30, 3)], [available(MONDAY, 9, 10)]))

        self.assertEqual(result.scheduled_tasks[0].task_id, "open")
        self.assertAlmostEqual(result.scheduled_tasks[0].weight, 0.6 * (3 / 5))

    def test_partial_plan_reports_remaining_time(self):
        task = TaskInput("part", "Partially feasible", 120, 4)
        result = optimize(request([task], [available(MONDAY, 9, 10)]))

        self.assertEqual(result.partially_scheduled_tasks[0].planned_minutes, 60)
        self.assertEqual(result.partially_scheduled_tasks[0].remaining_minutes, 60)
        self.assertIn("insufficient_capacity", result.partially_scheduled_tasks[0].diagnostic_codes)

    def test_multiple_tasks_can_be_fully_scheduled(self):
        tasks = [TaskInput("a", "A", 60, 4), TaskInput("b", "B", 90, 3)]
        result = optimize(request(tasks, [available(MONDAY, 9, 13)]))

        self.assertEqual({item.task_id for item in result.scheduled_tasks}, {"a", "b"})
        self.assertEqual(result.total_planned_minutes, 150)

    def test_manual_sessions_block_slots_cancelled_and_old_planned_optimizer_sessions_do_not(self):
        tasks = [TaskInput("work", "Manual conflict check", 120, 4)]
        fixed = [
            FixedSessionInput(at(MONDAY, 10), at(MONDAY, 11), "planned", "manual"),
            FixedSessionInput(at(MONDAY, 9), at(MONDAY, 10), "cancelled", "manual"),
            FixedSessionInput(at(MONDAY, 9), at(MONDAY, 10), "planned", "optimizer"),
        ]
        result = optimize(request(tasks, [available(MONDAY, 9, 12)], fixed_sessions=fixed))
        manual_start, manual_end = at(MONDAY, 10), at(MONDAY, 11)

        self.assertGreater(result.total_planned_minutes, 0)
        for session in result.sessions:
            self.assertFalse(
                session.start_at.astimezone(UTC) < manual_end and session.end_at.astimezone(UTC) > manual_start
            )

        limited = optimize(
            request(tasks, [available(MONDAY, 9, 12)], fixed_sessions=fixed, max_daily_minutes=90)
        )
        self.assertEqual(limited.daily_load[0].total_minutes, 90)

    def test_small_problem_matches_exhaustive_enumeration(self):
        tasks = [TaskInput("large", "Large", 60, 5), TaskInput("small", "Small", 30, 1)]
        req = request(tasks, [available(MONDAY, 9, 10)], max_daily_minutes=60, max_session_minutes=60)
        result = optimize(req)

        weights = [calculate_task_weight(task.priority, task.deadline, NOW) for task in tasks]
        required = [task.remaining_minutes // 30 for task in tasks]
        exhaustive_best = 0.0
        for choices in product(range(-1, len(tasks)), repeat=2):
            counts = [choices.count(index) for index in range(len(tasks))]
            if any(count > required[index] for index, count in enumerate(counts)):
                continue
            value = sum(weights[index] * count for index, count in enumerate(counts))
            value += sum(0.25 * weights[index] * required[index] for index, count in enumerate(counts) if count == required[index])
            exhaustive_best = max(exhaustive_best, value)

        self.assertAlmostEqual(result.objective_value, exhaustive_best)


class SolverStatusTests(unittest.TestCase):
    def test_optimal_feasible_infeasible_and_not_solved_are_distinguished(self):
        self.assertEqual(translate_solver_status(pulp.LpStatusOptimal, pulp.LpSolutionOptimal), SolverStatus.OPTIMAL)
        self.assertEqual(
            translate_solver_status(pulp.LpStatusNotSolved, pulp.LpSolutionIntegerFeasible),
            SolverStatus.FEASIBLE,
        )
        self.assertEqual(
            translate_solver_status(pulp.LpStatusOptimal, pulp.LpSolutionIntegerFeasible),
            SolverStatus.FEASIBLE,
        )
        self.assertEqual(translate_solver_status(pulp.LpStatusInfeasible, pulp.LpSolutionInfeasible), SolverStatus.INFEASIBLE)
        self.assertEqual(
            translate_solver_status(pulp.LpStatusNotSolved, pulp.LpSolutionNoSolutionFound),
            SolverStatus.NOT_SOLVED,
        )
        self.assertEqual(
            translate_solver_status(pulp.LpStatusOptimal, pulp.LpSolutionNoSolutionFound),
            SolverStatus.NOT_SOLVED,
        )


if __name__ == "__main__":
    unittest.main()
