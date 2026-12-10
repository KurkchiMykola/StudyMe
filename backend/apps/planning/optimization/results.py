"""Solution validation, study-session aggregation and unplanned-task diagnosis."""

from collections import defaultdict
from datetime import timezone

from apps.planning.optimization.model import ModelArtifacts
from apps.planning.optimization.slots import SLOT_SECONDS
from apps.planning.optimization.solver import SolverRun
from apps.planning.optimization.types import (
    DailyLoad,
    Diagnostic,
    OptimizationResult,
    PlannedSession,
    SolverStatus,
    TaskPlan,
    TaskStatus,
)

UTC = timezone.utc


def build_result(artifacts: ModelArtifacts, solver_run: SolverRun) -> OptimizationResult:
    diagnostics: list[Diagnostic] = []
    usable_solution = solver_run.status in {SolverStatus.OPTIMAL, SolverStatus.FEASIBLE}
    assignments = set(solver_run.assignments) if usable_solution else set()
    full_flags = dict(solver_run.full_flags) if usable_solution else {}

    if solver_run.status == SolverStatus.INFEASIBLE:
        diagnostics.append(Diagnostic("model_infeasible", "Solver підтвердив, що модель не має допустимого розв’язку.", severity="error"))
    elif solver_run.status == SolverStatus.NOT_SOLVED:
        diagnostics.append(Diagnostic("solver_not_solved", solver_run.message, severity="error"))

    fixed_limit_diagnostics = _fixed_session_diagnostics(artifacts)
    diagnostics.extend(fixed_limit_diagnostics)

    if usable_solution:
        violations = validate_solution(artifacts, assignments, full_flags)
        if violations:
            diagnostics.append(
                Diagnostic(
                    "invalid_solver_solution",
                    "Результат Solver не пройшов повторну перевірку обмежень; розклад не сформовано.",
                    severity="error",
                    details={"violations": " | ".join(violations)},
                )
            )
            assignments.clear()
            full_flags.clear()
            usable_solution = False

    slots_by_task: dict[int, list[int]] = defaultdict(list)
    for task_index, slot_index in assignments:
        slots_by_task[task_index].append(slot_index)

    outcomes: list[TaskPlan] = []
    for task_index, task in enumerate(artifacts.request.tasks):
        planned_slots = len(slots_by_task.get(task_index, ()))
        planned_minutes = planned_slots * 30
        required_slots = task.remaining_minutes // 30
        if planned_slots == required_slots and usable_solution:
            outcome_status = "scheduled"
        elif planned_slots:
            outcome_status = "partially_scheduled"
        else:
            outcome_status = "unscheduled"

        task_diagnostic = _task_diagnostic(artifacts, task_index, planned_slots, usable_solution, solver_run.status)
        outcomes.append(
            TaskPlan(
                task_id=task.id,
                title=task.title,
                required_minutes=task.remaining_minutes,
                planned_minutes=planned_minutes,
                remaining_minutes=max(0, task.remaining_minutes - planned_minutes),
                weight=artifacts.weights[task_index],
                status=outcome_status,
                diagnostic_codes=(task_diagnostic.code,) if task_diagnostic else (),
            )
        )
        if task_diagnostic:
            diagnostics.append(task_diagnostic)

    sessions = _form_sessions(artifacts, assignments)
    daily_load = _make_daily_load(artifacts, assignments)
    return OptimizationResult(
        solver_status=SolverStatus.NOT_SOLVED if any(item.code == "invalid_solver_solution" for item in diagnostics) else solver_run.status,
        objective_value=solver_run.objective_value if usable_solution else None,
        scheduled_tasks=tuple(item for item in outcomes if item.status == "scheduled"),
        partially_scheduled_tasks=tuple(item for item in outcomes if item.status == "partially_scheduled"),
        unscheduled_tasks=tuple(item for item in outcomes if item.status == "unscheduled"),
        sessions=sessions,
        total_planned_minutes=sum(item.duration_minutes for item in sessions),
        daily_load=daily_load,
        diagnostics=tuple(diagnostics),
        solver_message=solver_run.message,
    )


def validate_solution(
    artifacts: ModelArtifacts,
    assignments: set[tuple[int, int]],
    full_flags: dict[int, bool],
) -> tuple[str, ...]:
    """Independently verify solver output against every hard constraint."""
    request, candidates = artifacts.request, artifacts.candidates
    violations: list[str] = []
    task_slot_counts: dict[int, int] = defaultdict(int)
    slot_counts: dict[int, int] = defaultdict(int)
    planned_by_day: dict = defaultdict(int)

    for task_index, slot_index in assignments:
        if task_index < 0 or task_index >= len(request.tasks) or slot_index < 0 or slot_index >= len(candidates.calendar_slots):
            violations.append("assignment references an unknown task or slot")
            continue
        if slot_index not in candidates.eligible_by_task.get(task_index, ()):
            violations.append(f"task {task_index} uses an unavailable, late, fixed, or closed-task slot")
        task_slot_counts[task_index] += 1
        slot_counts[slot_index] += 1
        planned_by_day[candidates.calendar_slots[slot_index].local_date] += 1

    for slot_index, count in slot_counts.items():
        if count > 1:
            violations.append(f"slot {slot_index} is assigned more than once")

    for task_index, task in enumerate(request.tasks):
        required_slots = task.remaining_minutes // 30
        count = task_slot_counts[task_index]
        if count > required_slots:
            violations.append(f"task {task_index} exceeds its required slot count")
        expected_full = count == required_slots and task.status in {TaskStatus.NEW.value, TaskStatus.IN_PROGRESS.value}
        if task_index in artifacts.z_variables and full_flags.get(task_index, False) != expected_full:
            violations.append(f"task {task_index} full-plan variable does not match allocation completeness")

    for day, slot_count in planned_by_day.items():
        total_seconds = slot_count * SLOT_SECONDS + artifacts.fixed_seconds_by_day.get(day, 0.0)
        if total_seconds > request.max_daily_minutes * 60 + 1e-6:
            violations.append(f"daily load exceeds limit on {day.isoformat()}")

    max_consecutive = request.max_session_minutes // 30
    window_length = max_consecutive + 1
    for window_start in range(max(0, len(candidates.calendar_slots) - window_length + 1)):
        window_indices = range(window_start, window_start + window_length)
        fixed_count = sum(slot_index in artifacts.fixed_slot_indices for slot_index in window_indices)
        new_count = sum(slot_counts.get(slot_index, 0) for slot_index in window_indices)
        if new_count > max(0, max_consecutive - fixed_count):
            violations.append(f"consecutive study limit exceeded in slots {window_start}–{window_start + window_length - 1}")
            break

    return tuple(violations)


def _form_sessions(artifacts: ModelArtifacts, assignments: set[tuple[int, int]]) -> tuple[PlannedSession, ...]:
    ordered = sorted(assignments, key=lambda pair: artifacts.candidates.calendar_slots[pair[1]].start_at.astimezone(UTC))
    if not ordered:
        return ()

    groups: list[tuple[int, int, int]] = []
    current_task, current_slot = ordered[0]
    group_start = current_slot
    group_end = current_slot
    for task_index, slot_index in ordered[1:]:
        previous = artifacts.candidates.calendar_slots[group_end]
        current = artifacts.candidates.calendar_slots[slot_index]
        adjacent = previous.end_at.astimezone(UTC) == current.start_at.astimezone(UTC)
        if task_index == current_task and adjacent:
            group_end = slot_index
        else:
            groups.append((current_task, group_start, group_end))
            current_task, group_start, group_end = task_index, slot_index, slot_index
    groups.append((current_task, group_start, group_end))

    sessions: list[PlannedSession] = []
    for task_index, start_index, end_index in groups:
        task = artifacts.request.tasks[task_index]
        start = artifacts.candidates.calendar_slots[start_index]
        end = artifacts.candidates.calendar_slots[end_index]
        duration = int((end.end_at.astimezone(UTC) - start.start_at.astimezone(UTC)).total_seconds() // 60)
        sessions.append(PlannedSession(task.id, task.title, start.start_at, end.end_at, duration))
    return tuple(sessions)


def _make_daily_load(artifacts: ModelArtifacts, assignments: set[tuple[int, int]]) -> tuple[DailyLoad, ...]:
    planned_by_day: dict = defaultdict(int)
    for _task_index, slot_index in assignments:
        day = artifacts.candidates.calendar_slots[slot_index].local_date
        planned_by_day[day] += 30

    days = tuple(artifacts.fixed_seconds_by_day)
    rows = []
    for day in days:
        planned = planned_by_day.get(day, 0)
        fixed = artifacts.fixed_seconds_by_day[day] / 60.0
        rows.append(
            DailyLoad(
                date=day,
                planned_minutes=planned,
                fixed_minutes=round(fixed, 2),
                total_minutes=round(planned + fixed, 2),
                max_daily_minutes=artifacts.request.max_daily_minutes,
            )
        )
    return tuple(rows)


def _task_diagnostic(
    artifacts: ModelArtifacts,
    task_index: int,
    planned_slots: int,
    usable_solution: bool,
    solver_status: SolverStatus,
) -> Diagnostic | None:
    task = artifacts.request.tasks[task_index]
    if task.status not in {TaskStatus.NEW.value, TaskStatus.IN_PROGRESS.value}:
        return Diagnostic(
            "task_not_open",
            "Виконані та архівовані завдання не включаються до нового плану.",
            task_id=task.id,
        )
    if not usable_solution:
        code = "solver_infeasible" if solver_status == SolverStatus.INFEASIBLE else "solver_not_solved"
        return Diagnostic(code, "Немає перевіреного розв’язку для розподілу цього завдання.", task_id=task.id, severity="warning")

    required_slots = task.remaining_minutes // 30
    if planned_slots == required_slots:
        return None

    stats = artifacts.candidates.stats_by_task[task_index]
    details = {
        "required_slots": required_slots,
        "candidate_slots": len(stats.eligible_slot_indices),
        "planned_slots": planned_slots,
    }
    if task.deadline is not None and task.deadline.astimezone(UTC) <= artifacts.candidates.now.astimezone(UTC):
        code, message = "deadline_passed", "Дедлайн уже минув; слоти не можуть завершитися до нього."
    elif stats.available_slots == 0:
        code, message = "no_availability", "У періоді немає доступних 30-хвилинних слотів."
    elif stats.future_available_slots == 0:
        code, message = "no_future_availability", "У періоді не залишилося майбутніх доступних слотів."
    elif stats.before_deadline_slots == 0 and task.deadline is not None:
        code, message = "deadline_before_availability", "Доступні проміжки закінчуються пізніше за дедлайн."
    elif stats.blocked_by_fixed_sessions and len(stats.eligible_slot_indices) == 0:
        code, message = "fixed_sessions_conflict", "Доступні проміжки перетинаються з фіксованими навчальними сесіями."
    elif artifacts.request.max_daily_minutes < 30:
        code, message = "daily_limit_below_slot", "Денний ліміт менший за один слот тривалістю 30 хвилин."
    elif artifacts.request.max_session_minutes < 30:
        code, message = "session_limit_below_slot", "Максимальна безперервна сесія менша за слот тривалістю 30 хвилин."
    elif len(stats.eligible_slot_indices) < required_slots:
        code, message = "insufficient_capacity", "До дедлайну доступно менше слотів, ніж потрібно завданню."
    else:
        code, message = "shared_capacity_limit", "Слоти обмежені денним навантаженням, обов’язковими перервами або конкуруючими завданнями."
    severity = "warning" if planned_slots else "info"
    if planned_slots:
        details["remaining_slots"] = required_slots - planned_slots
    return Diagnostic(code, message, task_id=task.id, severity=severity, details=details)


def _fixed_session_diagnostics(artifacts: ModelArtifacts) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    for day, seconds in artifacts.fixed_seconds_by_day.items():
        if seconds > artifacts.request.max_daily_minutes * 60:
            diagnostics.append(
                Diagnostic(
                    "fixed_sessions_exceed_daily_limit",
                    f"Фіксовані сесії вже перевищують денний ліміт {day.isoformat()}; нові слоти на цей день не додано понад ліміт.",
                    severity="warning",
                    details={"date": day.isoformat(), "fixed_minutes": round(seconds / 60, 2)},
                )
            )

    max_consecutive = artifacts.request.max_session_minutes // 30
    window_length = max_consecutive + 1
    for window_start in range(max(0, len(artifacts.candidates.calendar_slots) - window_length + 1)):
        window_indices = range(window_start, window_start + window_length)
        fixed_count = sum(slot_index in artifacts.fixed_slot_indices for slot_index in window_indices)
        if fixed_count > max_consecutive:
            diagnostics.append(
                Diagnostic(
                    "fixed_session_exceeds_continuous_limit",
                    "Фіксовані сесії самі перевищують поточний ліміт безперервного навчання; оптимізатор не додає роботу до цих вікон.",
                    severity="warning",
                    details={"max_session_minutes": artifacts.request.max_session_minutes},
                )
            )
            break
    return diagnostics
